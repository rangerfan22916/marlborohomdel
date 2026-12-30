import io
import unittest
import re
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from scripts import update_stats


class UpdateStatsTests(unittest.TestCase):
    def test_schedule_only_marks_result_rows_final(self):
        source = """
        <table>
          <tr><th>Date</th><th>Opponent</th><th>Result</th><th>W-L</th></tr>
          <tr>
            <td>Mon, 12/28</td>
            <td><a href="/game/1254581">vs Manasquan/Point Beach</a> Winding River Holiday Tournament</td>
            <td>W 8-5</td><td>11-0</td><td><a href="/game/1254581">Result</a></td>
          </tr>
          <tr>
            <td>Mon, 1/4</td>
            <td><a href="/game/1176124">vs Brick</a></td>
            <td>7:45pm</td><td></td><td><a href="/game/1176124">Pre-Game</a></td>
          </tr>
        </table>
        """

        games = update_stats.parse_schedule(source)

        self.assertEqual(len(games), 2)
        self.assertTrue(games[0]["final"])
        self.assertEqual(games[0]["opponent"], "Manasquan/Point Beach")
        self.assertTrue(games[0]["tournament"])
        self.assertFalse(games[1]["final"])

    def test_parse_game_reconciles_period_and_player_stats(self):
        source = """
        <a href="/school/marlboro-marlboro/boysicehockey/season/2026-2027">Marlboro/Holmdel M</a>
        <table>
          <tr><th></th><th>1</th><th>2</th><th>3</th><th>Final</th></tr>
          <tr><td>Opponent (3-5)</td><td>2</td><td>2</td><td>1</td><td>5</td></tr>
          <tr><td>Marlboro/Holmdel (11-0)</td><td>2</td><td>0</td><td>6</td><td>8</td></tr>
        </table>
        <table>
          <tr><th></th><th>G</th><th>A</th><th>P</th><th>GWG</th><th>EVG</th><th>PPG</th><th>SHG</th><th>OTG</th></tr>
          <tr><td>Sasha Saks #13</td><td>8</td><td>3</td><td>11</td><td>1</td><td>3</td><td>1</td><td>0</td><td>0</td></tr>
        </table>
        <table>
          <tr><th></th><th>SA</th><th>Saves</th><th>GA</th><th>SV%</th><th>SO</th><th>GP</th></tr>
          <tr><td>Nick Silacci #1</td><td>43</td><td>38</td><td>5</td><td>.884</td><td>0</td><td>1</td></tr>
        </table>
        <table><tr><th></th><th>MB</th><th>M</th></tr>
          <tr><td>Shots on Goal</td><td>43</td><td>46</td></tr>
        </table>
        """
        roster = {
            "sashasaks": {"id": "sasha-saks", "name": "Sasha Saks", "position": "F"},
            "nicksilacci": {"id": "nick-silacci", "name": "Nick Silacci", "position": "G"},
        }
        scheduled = {
            "id": "1254581",
            "date": "Mon, 12/28",
            "opponent": "Opponent",
            "site": "vs",
            "scheduled_score": (8, 5),
        }

        game = update_stats.parse_game(source, scheduled, roster)

        self.assertEqual(game["periods"], [["1st", 2, 2], ["2nd", 0, 2], ["3rd", 6, 1]])
        self.assertEqual(game["scoring"], [["Sasha Saks", 8, 3]])
        self.assertEqual(game["goalies"], [["Nick Silacci", 43, 38, 5, ".884"]])
        self.assertEqual((game["teamShots"], game["opponentShots"]), (46, 43))

    def test_season_totals_reject_stale_source_data(self):
        with self.assertRaisesRegex(update_stats.UpdateError, "source may still be updating"):
            update_stats.verify_season_totals(
                [{"scoring": [["Sasha Saks", 1, 2]]}],
                {"totals": {"goals": 0, "assists": 2}},
            )

    def test_json_formatter_keeps_short_nested_stats_inline(self):
        formatted = update_stats.format_json({"periods": [["1st", 2, 2], ["2nd", 0, 2]]})

        self.assertIn('"periods": [["1st", 2, 2], ["2nd", 0, 2]]', formatted)

    def test_parse_career_records_matches_current_players(self):
        source = """
        <table>
          <tr><th>#</th><th>Player</th><th>Seasons</th><th>Points</th></tr>
          <tr>
            <td>1</td>
            <td><a href="/career/marlboro/new-player/">N. PlayerNew Player</a></td>
            <td>2024-25–2026-27 (3)</td><td>101</td>
          </tr>
        </table>
        """
        roster = {"newplayer": {"id": "new-player", "name": "New Player"}}

        records = update_stats.parse_career_records(source, "POINTS", roster)

        self.assertEqual(records["new-player"]["total"], 101)
        self.assertEqual(
            records["new-player"]["profile_url"],
            "https://njrecordbook.com/career/marlboro/new-player/",
        )

    def test_career_record_fetch_failure_does_not_block_stats_import(self):
        error_output = io.StringIO()
        with patch.object(
            update_stats,
            "fetch_html",
            side_effect=update_stats.UpdateError("HTTP Error 403: Forbidden"),
        ), redirect_stderr(error_output):
            records = update_stats.fetch_career_records({})

        self.assertEqual(records, {})
        self.assertIn("stats import will continue", error_output.getvalue())
        self.assertEqual(error_output.getvalue().count("HTTP Error 403"), 2)

    def test_honors_add_new_milestone_card_once(self):
        source = (Path(update_stats.ROOT) / "honors.html").read_text(encoding="utf-8")
        roster = {
            "tylerscarpino": {"id": "tyler-scarpino", "name": "Tyler Scarpino"},
            "newgoalie": {"id": "new-goalie", "name": "New Goalie"},
        }
        records = {
            "points": {
                "tyler-scarpino": {
                    "name": "Tyler Scarpino",
                    "total": 101,
                    "profile_url": "https://njrecordbook.com/career/marlboro/tyler-scarpino/",
                }
            },
            "saves": {
                "new-goalie": {
                    "name": "New Goalie",
                    "total": 1001,
                    "profile_url": "https://njrecordbook.com/career/marlboro/new-goalie/",
                }
            }
        }

        updated = update_stats.update_honors(source, [], roster, records)
        updated_again = update_stats.update_honors(updated, [], roster, records)
        updated_after_game = update_stats.update_honors(
            updated_again,
            [{
                "scoring": [["Tyler Scarpino", 1, 1]],
                "goalies": [["New Goalie", 40, 36, 4, ".900"]],
            }],
            roster,
            records,
        )

        self.assertEqual(updated_after_game.count('data-player-id="tyler-scarpino"'), 1)
        self.assertEqual(updated_after_game.count('data-player-id="new-goalie"'), 1)
        self.assertIn("103 career points", updated_after_game)
        self.assertIn("1,037 career saves", updated_after_game)

    def test_schedule_moves_finalized_game_out_of_upcoming(self):
        source = """
        <table><tbody>
          <tr><td>Previously played</td></tr>
          <!-- AUTO-RESULTS-START -->
              <!-- AUTO-RESULTS-END -->
        </tbody></table>
        <table><tbody>
          <tr data-source-game-id="1254581"><td>Mon, 12/28</td><td>Opponent</td></tr>
        </tbody></table>
        """
        game = {
            "id": "1254581",
            "date": "Mon, 12/28",
            "teamScore": 8,
            "opponentScore": 5,
        }
        scheduled = {
            "id": "1254581",
            "date": "Mon, 12/28",
            "opponent": "Opponent",
            "site": "vs",
            "record": "11-0",
            "tournament": False,
        }

        updated = update_stats.update_schedule(source, [game], {"1254581": scheduled})

        self.assertIn('href="game.html?game=1254581"', updated)
        self.assertNotIn('data-source-game-id="1254581"', updated)
        self.assertIn("W 8-5", updated)

    def test_schedule_result_uses_uploaded_opponent_logo(self):
        row = update_stats.render_result_row(
            {
                "id": "1249683",
                "teamScore": 3,
                "opponentScore": 1,
            },
            {
                "id": "1249683",
                "date": "Tue, 12/15",
                "opponent": "Gloucester Catholic",
                "site": "vs",
                "record": "5-0",
                "tournament": False,
            },
        )

        self.assertIn('src="photos/photos/GlousterCatholic.png"', row)
        self.assertIn('class="opponent-logo has-image"', row)

    def test_active_honor_cards_increment_from_new_game(self):
        source = (Path(update_stats.ROOT) / "honors.html").read_text(encoding="utf-8")
        roster = {
            "sashasaks": {"id": "sasha-saks", "name": "Sasha Saks", "position": "F"},
            "nicksilacci": {"id": "nick-silacci", "name": "Nick Silacci", "position": "G"},
        }
        game = {
            "scoring": [["Sasha Saks", 1, 3]],
            "goalies": [["Nick Silacci", 43, 38, 5, ".884"]],
        }

        updated = update_stats.update_honors(source, [game], roster)

        sasha_match = re.search(
            r'data-player-id="sasha-saks".*?<p class="honor-milestone-total">'
            r'(\d+) points · (\d+) G, (\d+) A</p>',
            source,
            re.DOTALL,
        )
        nick_match = re.search(
            r'data-player-id="nick-silacci".*?<p class="honor-milestone-total">'
            r'([\d,]+) career saves</p>',
            source,
            re.DOTALL,
        )
        self.assertIsNotNone(sasha_match)
        self.assertIsNotNone(nick_match)
        sasha_points = int(sasha_match.group(1)) + 1 + 3
        sasha_goals = int(sasha_match.group(2)) + 1
        sasha_assists = int(sasha_match.group(3)) + 3
        nick_saves = int(nick_match.group(1).replace(",", "")) + 38
        self.assertIn(
            f"{sasha_points} points · {sasha_goals} G, {sasha_assists} A",
            updated,
        )
        self.assertIn(f"{nick_saves:,} career saves", updated)
        self.assertIn("115 points · 38 G, 77 A", updated)


if __name__ == "__main__":
    unittest.main()
