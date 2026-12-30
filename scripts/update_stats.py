import html
import json
import re
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
SEASON_URL = "https://highschoolsports.nj.com/school/marlboro-marlboro/boysicehockey/season/2026-2027"
STATS_URL = f"{SEASON_URL}/stats"
GAME_URL = "https://highschoolsports.nj.com/game/{}"
CAREER_POINTS_URL = "https://njrecordbook.com/boys-ice-hockey/marlboro/records/?stat=total_points"
CAREER_SAVES_URL = "https://njrecordbook.com/boys-ice-hockey/marlboro/records/?stat=total_saves"
SKATER_STATS = {
    "G": "goals",
    "A": "assists",
    "P": "points",
    "GWG": "gameWinningGoals",
    "EVG": "evenStrengthGoals",
    "PPG": "powerPlayGoals",
    "SHG": "shortHandedGoals",
    "OTG": "overtimeGoals",
}
GOALIE_STATS = {
    "SA": "shotsAgainst",
    "SAVES": "saves",
    "GA": "goalsAgainst",
    "SV%": "savePercentage",
    "SO": "shutouts",
    "GP": "gamesPlayed",
}
OPPONENT_LOGOS = {
    "redbankjacksonsouthamboy": ("Redbank-jackson-southamboy.png", "Red Bank/Jackson/South Amboy"),
    "catholic": ("RedBankCatholic.png", "Red Bank Catholic"),
    "freeholdbororaritancoltsneck": ("FreeholdBoro.png", "Freehold Boro"),
    "howellmatawan": ("Howell.png", "Howell"),
    "gloucestercatholic": ("GlousterCatholic.png", "Gloucester Catholic"),
    "middletownsouth": ("middletownsouth.png", "Middletown South"),
    "tomsriver": ("Tomsriver.png", "Toms River"),
    "christianbrothers": ("ChristianBrothers.png", "Christian Brothers"),
    "oceanshoremonmouth": ("Ocean.png", "Ocean"),
    "laceybarnegat": ("Lacey.png", "Lacey"),
    "manasquanpointbeach": ("Manasquan.png", "Manasquan"),
    "brick": ("Brick.png", "Brick"),
    "middletownnorth": ("middletownnorth.png", "Middletown North"),
    "wallkeansburghenryhudson": ("wall.png", "Wall"),
    "manalapan": ("manalapan.png", "Manalapan"),
    "freeholdtownshippointboro": ("freeholdtownship.png", "Freehold Township"),
    "bridgewaterraritan": ("bridgewater-raritan.png", "Bridgewater-Raritan"),
    "hunterdoncentral": ("hunerdoncentral.png", "Hunterdon Central"),
}


class UpdateError(Exception):
    pass


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.table_depth = 0
        self.table = None
        self.row = None
        self.cell = None
        self.link = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            if self.table_depth == 0:
                self.table = {"rows": []}
                self.tables.append(self.table)
            self.table_depth += 1
        elif self.table_depth == 1 and tag == "tr":
            self.row = {"cells": [], "links": []}
        elif self.table_depth == 1 and tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif self.table_depth == 1 and tag == "a" and self.row is not None:
            self.link = {"href": attrs.get("href", ""), "text": []}

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.link is not None:
            self.link["text"].append(data)

    def handle_endtag(self, tag):
        if self.table_depth == 1 and tag == "a" and self.link is not None:
            self.link["text"] = normalize_space("".join(self.link["text"]))
            self.row["links"].append(self.link)
            self.link = None
        elif self.table_depth == 1 and tag in ("td", "th") and self.cell is not None:
            self.row["cells"].append(normalize_space("".join(self.cell)))
            self.cell = None
        elif self.table_depth == 1 and tag == "tr" and self.row is not None:
            if self.row["cells"]:
                self.table["rows"].append(self.row)
            self.row = None
        elif tag == "table":
            self.table_depth -= 1
            if self.table_depth == 0:
                self.table = None


def normalize_space(value):
    return " ".join(value.split())


def normalize_name(value):
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def parse_count(value):
    if isinstance(value, int):
        return value
    value = value.strip().replace(",", "")
    if value in ("", "-", "—", "–"):
        return 0
    if not value.isdigit():
        raise UpdateError(f"Expected a whole-number stat, got {value!r}.")
    return int(value)


def clean_player_name(value):
    value = re.split(r"\s+#\d+\b", value, maxsplit=1)[0]
    return normalize_space(value)


def marlboro_team_code(source):
    links = re.findall(
        r'<a[^>]+href=["\']/school/marlboro-marlboro/boysicehockey/season/2026-2027["\'][^>]*>(.*?)</a>',
        source,
        re.DOTALL,
    )
    for link in links:
        text = normalize_space(re.sub(r"<[^>]+>", " ", html.unescape(link)))
        if "marlboro" in text.casefold():
            code = re.search(r"\b([A-Z]{1,3})$", text)
            if code:
                return code.group(1)
    raise UpdateError("Could not determine Marlboro's team code from the game page.")


def fetch_html(url):
    request = Request(url, headers={"User-Agent": "Marlboro-Holmdel-Stats-Updater/1.0"})
    try:
        with urlopen(request, timeout=30) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")
    except (HTTPError, URLError, TimeoutError) as error:
        raise UpdateError(f"Could not fetch {url}: {error}") from error


def parse_tables(source):
    parser = TableParser()
    parser.feed(source)
    parser.close()
    return parser.tables


def parse_schedule(source):
    schedule = []
    for table in parse_tables(source):
        for row in table["rows"]:
            cells = row["cells"]
            if len(cells) < 3 or not re.match(r"^[A-Z][a-z]{2}, \d{1,2}/\d{1,2}$", cells[0]):
                continue

            game_link = next(
                (link for link in row["links"] if re.search(r"/game/(\d+)", link["href"])),
                None,
            )
            if not game_link:
                continue
            game_id = re.search(r"/game/(\d+)", game_link["href"]).group(1)
            location = re.match(r"^(vs|@)\s*", cells[1], re.IGNORECASE)
            if not location:
                raise UpdateError(f"Could not determine home/away for game {game_id}.")
            opponent = re.sub(r"^(vs|@)\s*", "", cells[1], flags=re.IGNORECASE)
            tournament = "Winding River Holiday Tournament" in opponent
            opponent = normalize_space(opponent.replace("Winding River Holiday Tournament", ""))
            score = re.match(r"^[WLT]\s+(\d+)-(\d+)$", cells[2])
            is_final = bool(score) and any(link["text"].casefold() == "result" for link in row["links"])
            schedule.append({
                "id": game_id,
                "date": cells[0],
                "opponent": opponent,
                "site": "at" if location.group(1) == "@" else "vs",
                "final": is_final,
                "scheduled_score": tuple(map(int, score.groups())) if score else None,
                "record": cells[3] if len(cells) > 3 else "",
                "time": cells[2] if not score else "",
                "tournament": tournament,
            })
    if not schedule:
        raise UpdateError("No games were found on the NJ.com season schedule.")
    return schedule


def header_map(table, required):
    for row in table["rows"]:
        columns = {cell.strip().upper(): index for index, cell in enumerate(row["cells"])}
        if required.issubset(columns):
            return columns
    return None


def find_player_rows(tables, headers, roster_by_name, eligible_positions):
    matches = []
    for table in tables:
        columns = header_map(table, set(headers))
        if not columns:
            continue
        player_rows = []
        for row in table["rows"]:
            cells = row["cells"]
            if len(cells) < 2 or cells[0].casefold().startswith("total"):
                continue
            display_name = next((cell for cell in cells if re.search(r"\s+#\d+\b", cell)), "")
            if not display_name:
                continue
            name = clean_player_name(display_name)
            player = roster_by_name.get(normalize_name(name))
            if player and player.get("position") in eligible_positions:
                player_rows.append((player, cells, columns))
        if player_rows:
            matches.append(player_rows)
    if not matches:
        raise UpdateError(f"Could not find Marlboro players in a {', '.join(headers)} table.")
    return max(matches, key=len)


def parse_game(source, schedule_entry, players_by_name):
    tables = parse_tables(source)
    scoreboard = None
    for table in tables:
        if not table["rows"] or "FINAL" not in [cell.upper() for cell in table["rows"][0]["cells"]]:
            continue
        header = table["rows"][0]["cells"]
        team_rows = [
            row["cells"] for row in table["rows"][1:]
            if len(row["cells"]) == len(header)
            and all(re.fullmatch(r"\d+", cell) for cell in row["cells"][1:])
        ]
        if len(team_rows) >= 2:
            scoreboard = (header, team_rows[:2])
            break
    if not scoreboard:
        raise UpdateError(f"Could not parse the score by period for game {schedule_entry['id']}.")

    header, team_rows = scoreboard
    team_index = next(
        (index for index, row in enumerate(team_rows) if "marlboro" in row[0].casefold()),
        None,
    )
    if team_index is None:
        raise UpdateError(f"Could not identify Marlboro in game {schedule_entry['id']}.")
    own_row = team_rows[team_index]
    opponent_row = team_rows[1 - team_index]
    team_score = int(own_row[-1])
    opponent_score = int(opponent_row[-1])
    if schedule_entry["scheduled_score"] != (team_score, opponent_score):
        raise UpdateError(f"Schedule and box-score results disagree for game {schedule_entry['id']}.")

    period_names = {"1": "1st", "2": "2nd", "3": "3rd", "4": "4th", "5": "5th"}
    periods = []
    for index, label in enumerate(header[1:-1], start=1):
        period = period_names.get(label.upper(), label.upper())
        periods.append([period, int(own_row[index]), int(opponent_row[index])])

    scoring_rows = find_player_rows(tables, set(SKATER_STATS), players_by_name, {"F", "D"})
    scoring = []
    for player, cells, columns in scoring_rows:
        goals = parse_count(cells[columns["G"]])
        assists = parse_count(cells[columns["A"]])
        if goals or assists:
            scoring.append([player["name"], goals, assists])
    if sum(row[1] for row in scoring) != team_score:
        raise UpdateError(f"Scoring table goals do not match the final score for game {schedule_entry['id']}.")

    goalie_rows = find_player_rows(tables, set(GOALIE_STATS), players_by_name, {"G"})
    goalies = []
    for player, cells, columns in goalie_rows:
        shots = parse_count(cells[columns["SA"]])
        saves = parse_count(cells[columns["SAVES"]])
        goals_against = parse_count(cells[columns["GA"]])
        if shots or saves or goals_against:
            save_percentage = cells[columns["SV%"]].strip().replace("-", "—") or "—"
            if saves + goals_against != shots:
                raise UpdateError(f"Goaltending totals do not reconcile for {player['name']} in game {schedule_entry['id']}.")
            goalies.append([player["name"], shots, saves, goals_against, save_percentage])
    if not goalies or sum(row[3] for row in goalies) != opponent_score:
        raise UpdateError(f"Goalie totals do not match the final score for game {schedule_entry['id']}.")

    shots = None
    team_code = marlboro_team_code(source)
    for table in tables:
        shot_row = next(
            (
                row["cells"] for row in table["rows"]
                if row["cells"] and row["cells"][0].casefold() == "shots on goal"
            ),
            None,
        )
        header_row = next(
            (
                row["cells"] for row in table["rows"]
                if len(row["cells"]) >= 3 and row["cells"][0] == ""
            ),
            None,
        )
        if shot_row and header_row and team_code in header_row:
            team_column = header_row.index(team_code)
            opponent_column = next(
                (index for index in range(1, len(header_row)) if index != team_column),
                None,
            )
            if opponent_column is not None and len(shot_row) > max(team_column, opponent_column):
                shots = (
                    parse_count(shot_row[team_column]),
                    parse_count(shot_row[opponent_column]),
                )
                break
    if not shots:
        raise UpdateError(f"Could not find shots on goal for game {schedule_entry['id']}.")
    team_shots, opponent_shots = shots

    return {
        "id": schedule_entry["id"],
        "date": schedule_entry["date"],
        "opponent": schedule_entry["opponent"],
        "site": schedule_entry["site"],
        "teamScore": team_score,
        "opponentScore": opponent_score,
        "periods": periods,
        "teamShots": team_shots,
        "opponentShots": opponent_shots,
        "scoring": scoring,
        "goalies": goalies,
    }


def parse_season_stats(source, players_by_name):
    tables = parse_tables(source)
    scoring_rows = find_player_rows(tables, set(SKATER_STATS), players_by_name, {"F", "D"})
    goalie_rows = find_player_rows(tables, set(GOALIE_STATS), players_by_name, {"G"})
    skaters = {}
    goalies = {}
    totals = find_total_row(tables, SKATER_STATS)
    goalie_totals = find_total_row(tables, GOALIE_STATS)
    for player, cells, columns in scoring_rows:
        skaters[player["id"]] = {
            field: official_value(cells[index])
            for column, field in SKATER_STATS.items()
            for index in [columns[column]]
        }
    for player, cells, columns in goalie_rows:
        goalies[player["id"]] = {
            field: official_value(cells[index])
            for column, field in GOALIE_STATS.items()
            for index in [columns[column]]
        }

    if not totals:
        raise UpdateError("Could not find the team scoring totals on the NJ.com stats page.")
    if not goalie_totals:
        raise UpdateError("Could not find the team goalie totals on the NJ.com stats page.")
    for field in SKATER_STATS.values():
        row_total = sum(parse_count(player[field]) for player in skaters.values())
        if row_total != parse_count(totals[field]):
            raise UpdateError(f"Player {field} rows do not match the NJ.com team total.")
    for field in ("shotsAgainst", "saves", "goalsAgainst", "shutouts"):
        row_total = sum(parse_count(player[field]) for player in goalies.values())
        if row_total != parse_count(goalie_totals[field]):
            raise UpdateError(f"Player goalie {field} rows do not match the NJ.com team total.")
    return {
        "skaters": skaters,
        "goalies": goalies,
        "totals": totals,
        "goalie_totals": goalie_totals,
    }


def parse_career_records(source, stat_column, players_by_name):
    records = {}
    for table in parse_tables(source):
        columns = header_map(table, {"PLAYER", stat_column})
        if not columns:
            continue
        for row in table["rows"]:
            if len(row["cells"]) <= max(columns["PLAYER"], columns[stat_column]):
                continue
            matched_profile = next(
                (
                    (link, candidate)
                    for link in row["links"]
                    if link["href"].startswith("/career/marlboro/")
                    for candidate in players_by_name.values()
                    if normalize_name(link["text"]).endswith(normalize_name(candidate["name"]))
                ),
                None,
            )
            if not matched_profile:
                continue
            profile, player = matched_profile
            if player["id"] in records:
                raise UpdateError(f"NJ Record Book lists {player['name']} more than once.")
            records[player["id"]] = {
                "name": player["name"],
                "total": parse_count(row["cells"][columns[stat_column]]),
                "profile_url": f"https://njrecordbook.com{profile['href']}",
            }
    if not records:
        raise UpdateError(f"Could not find active players in the NJ Record Book {stat_column.lower()} table.")
    return records


def fetch_career_records(players_by_name):
    records = {}
    for record_type, url, stat_column in (
        ("points", CAREER_POINTS_URL, "POINTS"),
        ("saves", CAREER_SAVES_URL, "SAVES"),
    ):
        try:
            records[record_type] = parse_career_records(
                fetch_html(url),
                stat_column,
                players_by_name,
            )
        except UpdateError as error:
            print(
                f"Could not refresh {record_type} career records; stats import will continue: {error}",
                file=sys.stderr,
            )
    return records


def find_total_row(tables, stat_fields):
    required = set(stat_fields)
    for table in tables:
        columns = header_map(table, required)
        if not columns:
            continue
        for row in table["rows"]:
            cells = row["cells"]
            if cells and cells[0].casefold().startswith("total"):
                return {
                    field: official_value(cells[index])
                    for column, field in stat_fields.items()
                    for index in [columns[column]]
                }
    return {}


def official_value(value):
    value = value.strip()
    if value in ("", "-", "–"):
        return "—"
    return value


def update_players(players, season_stats):
    for player in players:
        if player["id"] in season_stats["skaters"]:
            player.setdefault("stats", {})["scoring"] = season_stats["skaters"][player["id"]]
        if player["id"] in season_stats["goalies"]:
            player.setdefault("stats", {})["goaltending"] = season_stats["goalies"][player["id"]]


def verify_season_totals(games, season_stats):
    expected = {"goals": 0, "assists": 0}
    for game in games:
        for _, goals, assists in game["scoring"]:
            expected["goals"] += goals
            expected["assists"] += assists
    expected["points"] = expected["goals"] + expected["assists"]
    actual = season_stats["totals"]
    for field in ("goals", "assists", "points"):
        if expected[field] != parse_count(actual[field]):
            raise UpdateError(
                f"Season {field} in box scores ({expected[field]}) does not match NJ.com ({actual[field]}). "
                "The source may still be updating; the next scheduled run will retry."
            )


def render_result_row(game, schedule_entry):
    result = "W" if game["teamScore"] > game["opponentScore"] else "L"
    if game["teamScore"] == game["opponentScore"]:
        result = "T"
    location_class = "away-game" if schedule_entry["site"] == "at" else "home-game"
    site = "away" if schedule_entry["site"] == "at" else "home"
    tournament = '<span class="game-note">Winding River Holiday Tournament</span>' if schedule_entry["tournament"] else ""
    opponent = html.escape(schedule_entry["opponent"])
    logo = OPPONENT_LOGOS.get(normalize_name(schedule_entry["opponent"]))
    if logo:
        filename, logo_name = logo
        logo_markup = (
            f'<div class="opponent-logo has-image" aria-label="{html.escape(logo_name, quote=True)} logo">'
            f'<img src="photos/photos/{html.escape(filename, quote=True)}" alt=""></div>'
        )
    else:
        logo_markup = '<div class="opponent-logo" data-colors="#263b70,#f4c220" aria-label="Opponent mark"><span>OPP</span></div>'
    return (
        f'<article class="schedule-result-card" data-site="{site}">'
        f'<time>{html.escape(schedule_entry["date"])}</time>'
        f'{logo_markup}'
        f'<div class="schedule-result-copy"><span class="game-site {location_class}">{schedule_entry["site"]}</span>'
        f'<a href="game.html?game={game["id"]}">{opponent}</a>{tournament}</div>'
        f'<strong class="schedule-win">{result} {game["teamScore"]}-{game["opponentScore"]}</strong>'
        f'<span class="schedule-record">{html.escape(schedule_entry["record"])}</span></article>'
    )


def update_schedule(source, new_games, schedule_by_id):
    marker = re.compile(
        r"(<!-- AUTO-RESULTS-START -->)(.*?)(<!-- AUTO-RESULTS-END -->)",
        re.DOTALL,
    )
    match = marker.search(source)
    if not match:
        raise UpdateError("Could not find the automatic results section in schedule.html.")
    existing_rows = match.group(2).strip()
    new_rows = [render_result_row(game, schedule_by_id[game["id"]]) for game in new_games]
    result_content = "\n              ".join(part for part in (existing_rows, *new_rows) if part)
    source = marker.sub(
        lambda found: f"{found.group(1)}\n              {result_content}\n              {found.group(3)}",
        source,
        count=1,
    )
    for game in new_games:
        game_id = re.escape(game["id"])
        row_pattern = re.compile(
            rf'(?:<tr[^>]*data-source-game-id="{game_id}"[^>]*>.*?</tr>|'
            rf'<article[^>]*data-source-game-id="{game_id}"[^>]*>.*?</article>)',
            re.DOTALL,
        )
        source, removed = row_pattern.subn("", source, count=1)
        if removed != 1:
            raise UpdateError(
                f"Game {game['id']} finalized but has no matching upcoming row in schedule.html."
            )
    return source


def render_milestone_card(player_id, record, record_type):
    total = record["total"]
    is_points = record_type == "points"
    mark = f"{total:,}"
    club = "100-point club" if is_points else "1,000-save club"
    total_text = f"{mark} career points" if is_points else f"{mark} career saves"
    return (
        f'<article class="honor-milestone" data-player-id="{html.escape(player_id, quote=True)}">'
        f'<div class="honor-milestone-mark" aria-hidden="true">{mark}</div>'
        f'<div class="honor-milestone-copy">'
        f'<p class="honor-milestone-label">{club}</p>'
        f'<h3>{html.escape(record["name"])}</h3>'
        f'<p class="honor-milestone-total">{total_text}</p>'
        f'<a class="honor-milestone-link" href="{html.escape(record["profile_url"], quote=True)}">'
        'NJ Record Book profile <span aria-hidden="true">↗</span></a>'
        "</div></article>"
    )


def add_milestone_cards(source, record_type, cards):
    if not cards:
        return source
    marker = record_type.upper()
    start = f"<!-- AUTO-{marker}-MILESTONES-START -->"
    end = f"<!-- AUTO-{marker}-MILESTONES-END -->"
    match = re.search(f"({re.escape(start)})(.*?)({re.escape(end)})", source, re.DOTALL)
    if not match:
        raise UpdateError(f"Could not find the automatic {record_type} milestone section in honors.html.")
    existing = match.group(2).strip()
    content = "\n              ".join(part for part in (existing, *cards) if part)
    return source[:match.start()] + start + "\n              " + content + "\n              " + end + source[match.end():]


def update_honors(source, games, players_by_name, career_records=None):
    scoring_by_id = {}
    saves_by_id = {}
    for game in games:
        for name, goals, assists in game["scoring"]:
            player = players_by_name.get(normalize_name(name))
            if player:
                totals = scoring_by_id.setdefault(player["id"], [0, 0])
                totals[0] += goals
                totals[1] += assists
        for name, _, saves, _, _ in game["goalies"]:
            player = players_by_name.get(normalize_name(name))
            if player:
                saves_by_id[player["id"]] = saves_by_id.get(player["id"], 0) + saves

    card_pattern = re.compile(
        r'(<article class="honor-milestone" data-player-id="([^"]+)">)(.*?)(</article>)',
        re.DOTALL,
    )
    card_ids = [match.group(2) for match in card_pattern.finditer(source)]
    if len(card_ids) != len(set(card_ids)):
        raise UpdateError("An active record milestone player appears more than once.")
    updated_ids = set()

    def update_card(match):
        player_id = match.group(2)
        body = match.group(3)
        if player_id in scoring_by_id:
            goals, assists = scoring_by_id[player_id]
            total_pattern = re.compile(
                r"(\d[\d,]*) (points|career points)(?: · (\d[\d,]*) G, (\d[\d,]*) A)?"
            )
            total_match = total_pattern.search(body)
            if not total_match:
                raise UpdateError(f"Could not update the career points milestone for {player_id}.")
            points = int(total_match.group(1).replace(",", ""))
            if total_match.group(3) and total_match.group(4):
                career_goals = int(total_match.group(3).replace(",", ""))
                career_assists = int(total_match.group(4).replace(",", ""))
                updated_total = (
                    f"{points + goals + assists} points · "
                    f"{career_goals + goals} G, {career_assists + assists} A"
                )
            else:
                updated_total = f"{points + goals + assists} career points"
            body = total_pattern.sub(updated_total, body, count=1)
            mark_pattern = re.compile(
                r'(<div class="honor-milestone-mark" aria-hidden="true">)([\d,]+)(</div>)'
            )
            body, count = mark_pattern.subn(
                lambda found: f"{found.group(1)}{points + goals + assists}{found.group(3)}",
                body,
                count=1,
            )
            if count != 1:
                raise UpdateError(f"Could not update the career points badge for {player_id}.")
            updated_ids.add(player_id)
        if player_id in saves_by_id:
            save_pattern = re.compile(r"([\d,]+) career saves")
            save_match = save_pattern.search(body)
            if not save_match:
                raise UpdateError(f"Could not update the career saves milestone for {player_id}.")
            saves = int(save_match.group(1).replace(",", "")) + saves_by_id[player_id]
            body = save_pattern.sub(f"{saves:,} career saves", body, count=1)
            mark_pattern = re.compile(
                r'(<div class="honor-milestone-mark" aria-hidden="true">)([\d,]+)(</div>)'
            )
            body, count = mark_pattern.subn(
                lambda found: f"{found.group(1)}{saves:,}{found.group(3)}",
                body,
                count=1,
            )
            if count != 1:
                raise UpdateError(f"Could not update the career saves badge for {player_id}.")
            updated_ids.add(player_id)
        return f"{match.group(1)}{body}{match.group(4)}"

    result = card_pattern.sub(update_card, source)
    expected_ids = set(scoring_by_id) | set(saves_by_id)
    if updated_ids != expected_ids.intersection({match.group(2) for match in card_pattern.finditer(source)}):
        raise UpdateError("One or more active record milestone cards could not be updated.")

    existing_ids = {match.group(2) for match in card_pattern.finditer(result)}
    career_records = career_records or {}
    for record_type, threshold in (("points", 100), ("saves", 1000)):
        cards = []
        for player_id, record in career_records.get(record_type, {}).items():
            if record["total"] >= threshold and player_id not in existing_ids:
                cards.append(render_milestone_card(player_id, record, record_type))
                existing_ids.add(player_id)
        result = add_milestone_cards(result, record_type, cards)
    return result


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise UpdateError(f"Could not read {path.name}: {error}") from error


def save_json(path, data):
    path.write_text(format_json(data) + "\n", encoding="utf-8")


def format_json(value, depth=0):
    indent = "  " * depth
    if isinstance(value, dict):
        if not value:
            return "{}"
        entries = [
            f'{indent}  {json.dumps(key, ensure_ascii=False)}: {format_json(item, depth + 1)}'
            for key, item in value.items()
        ]
        return "{\n" + ",\n".join(entries) + f"\n{indent}" + "}"
    if isinstance(value, list):
        if not value:
            return "[]"
        if all(not isinstance(item, (dict, list)) for item in value):
            return json.dumps(value, ensure_ascii=False)
        if all(
            isinstance(item, list)
            and all(not isinstance(child, (dict, list)) for child in item)
            for item in value
        ):
            inline = json.dumps(value, ensure_ascii=False)
            if len(indent) + len(inline) <= 120:
                return inline
            return "[\n" + ",\n".join(
                f'{"  " * (depth + 1)}{json.dumps(item, ensure_ascii=False)}'
                for item in value
            ) + f"\n{indent}]"
        return "[\n" + ",\n".join(
            f'{"  " * (depth + 1)}{format_json(item, depth + 1)}'
            for item in value
        ) + f"\n{indent}]"
    return json.dumps(value, ensure_ascii=False)


def main():
    games_path = ROOT / "games.json"
    players_path = ROOT / "players.json"
    schedule_path = ROOT / "schedule.html"
    honors_path = ROOT / "honors.html"
    stats_meta_path = ROOT / "stats-meta.json"
    games_data = load_json(games_path)
    players_data = load_json(players_path)
    if not isinstance(games_data.get("games"), list) or not isinstance(players_data.get("players"), list):
        raise UpdateError("games.json and players.json must contain games and players arrays.")

    players_by_name = {normalize_name(player["name"]): player for player in players_data["players"]}
    existing_ids = {str(game["id"]) for game in games_data["games"]}
    schedule = parse_schedule(fetch_html(SEASON_URL))
    new_schedule_entries = [
        entry for entry in schedule if entry["final"] and entry["id"] not in existing_ids
    ]
    new_games = [
        parse_game(fetch_html(GAME_URL.format(entry["id"])), entry, players_by_name)
        for entry in new_schedule_entries
    ]
    schedule_html = None
    if new_games:
        all_games = games_data["games"] + new_games
        season_stats = parse_season_stats(fetch_html(STATS_URL), players_by_name)
        verify_season_totals(all_games, season_stats)
        schedule_html = update_schedule(
            schedule_path.read_text(encoding="utf-8"),
            new_games,
            {entry["id"]: entry for entry in new_schedule_entries},
        )
        update_players(players_data["players"], season_stats)
        games_data["games"] = all_games

    career_records = fetch_career_records(players_by_name) if new_games else {}
    honors_source = honors_path.read_text(encoding="utf-8")
    honors_html = update_honors(
        honors_source,
        new_games,
        players_by_name,
        career_records,
    )
    if new_games:
        stats_meta = load_json(stats_meta_path)
        stats_meta["lastUpdated"] = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
        save_json(games_path, games_data)
        save_json(players_path, players_data)
        save_json(stats_meta_path, stats_meta)
        schedule_path.write_text(schedule_html, encoding="utf-8")
        print(f"Added {len(new_games)} final game(s): {', '.join(game['id'] for game in new_games)}.")
    else:
        print("No new final games.")
    if honors_html != honors_source:
        honors_path.write_text(honors_html, encoding="utf-8")
        print("Updated active career milestone cards.")


if __name__ == "__main__":
    try:
        main()
    except UpdateError as error:
        print(f"Stats update failed: {error}", file=sys.stderr)
        sys.exit(1)
