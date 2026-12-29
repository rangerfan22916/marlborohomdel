const profileMessage = document.querySelector("#profile-message");
const profile = document.querySelector("#player-profile");
const profileError = document.querySelector("#profile-error");
const profileStats = document.querySelector("#profile-stats");
const noProfileStats = document.querySelector("#profile-no-stats");
const profileBackLink = document.querySelector("#profile-back-link");
const profileGamesMessage = document.querySelector("#profile-games-message");
const profileGamesNote = document.querySelector("#profile-games-note");
const profileGamesTable = document.querySelector("#profile-games-table");
const profileGamesHead = document.querySelector("#profile-games-head");
const profileGamesRows = document.querySelector("#profile-games-rows");
const positionLabels = { F: "Forward", D: "Defense", G: "Goaltender" };

function addStatGroup(title, values) {
  const group = document.createElement("section");
  group.className = "stat-group";
  const heading = document.createElement("h3");
  heading.textContent = title;
  group.append(heading);

  const grid = document.createElement("div");
  grid.className = "profile-stats-grid";
  Object.entries(values).forEach(([label, value]) => {
    const tile = document.createElement("div");
    tile.className = "stat-tile";
    const result = document.createElement("strong");
    result.textContent = value ?? "—";
    const caption = document.createElement("span");
    caption.textContent = label;
    tile.append(result, caption);
    grid.append(tile);
  });
  group.append(grid);
  profileStats.append(group);
}

function normalizedName(value) {
  return value.toLowerCase().replace(/[^a-z0-9]/g, "");
}

function addGameCell(row, value) {
  const cell = document.createElement("td");
  cell.textContent = value;
  row.append(cell);
  return cell;
}

function setGameLogHead(labels) {
  const row = document.createElement("tr");
  labels.forEach((label) => {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = label;
    row.append(cell);
  });
  profileGamesHead.replaceChildren(row);
}

function addGameLogBaseCells(row, game) {
  addGameCell(row, game.date);
  const opponentCell = document.createElement("td");
  const location = document.createElement("span");
  location.className = `game-site ${game.site === "at" ? "away-game" : "home-game"}`;
  location.textContent = game.site;
  const link = document.createElement("a");
  link.href = `game.html?game=${encodeURIComponent(game.id)}`;
  link.textContent = game.opponent;
  opponentCell.append(location, link);
  row.append(opponentCell);

  const outcome = game.teamScore > game.opponentScore
    ? "W"
    : game.teamScore < game.opponentScore ? "L" : "T";
  addGameCell(row, `${outcome} ${game.teamScore}-${game.opponentScore}`);
}

async function loadPlayerGameLog(player) {
  const response = await fetch("games.json", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Could not load games.json (${response.status}).`);
  }
  const data = await response.json();
  if (!Array.isArray(data.games)) {
    throw new Error("games.json must contain a games array.");
  }

  const games = data.games.slice().reverse();
  const isGoalie = player.position === "G";
  setGameLogHead(
    isGoalie
      ? ["Date", "Opponent", "Result", "SA", "Saves", "GA", "SV%"]
      : ["Date", "Opponent", "Result", "G", "A", "P"]
  );

  if (isGoalie) {
    const appearances = games.flatMap((game) => {
      const goalie = game.goalies.find((entry) => normalizedName(entry[0]) === normalizedName(player.name));
      return goalie ? [{ game, goalie }] : [];
    });
    if (!appearances.length) {
      profileGamesMessage.textContent = "No goalie appearances are recorded yet.";
      return;
    }
    appearances.forEach(({ game, goalie }) => {
      const row = document.createElement("tr");
      addGameLogBaseCells(row, game);
      goalie.slice(1).forEach((value) => addGameCell(row, value));
      profileGamesRows.append(row);
    });
  } else {
    if (!games.length) {
      profileGamesMessage.textContent = "No completed games are available yet.";
      return;
    }
    games.forEach((game) => {
      const scoring = game.scoring.find((entry) => normalizedName(entry[0]) === normalizedName(player.name));
      const goals = scoring?.[1] ?? 0;
      const assists = scoring?.[2] ?? 0;
      const row = document.createElement("tr");
      addGameLogBaseCells(row, game);
      [goals, assists, goals + assists].forEach((value) => addGameCell(row, String(value)));
      profileGamesRows.append(row);
    });
    profileGamesNote.textContent =
      "Zeroes mean no goals or assists were recorded; the game data does not track player appearances.";
    profileGamesNote.hidden = false;
  }

  profileGamesTable.hidden = false;
  profileGamesMessage.textContent = "";
  profileGamesMessage.hidden = true;
}

async function loadPlayerProfile() {
  const response = await fetch("players.json", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Could not load players.json (${response.status}).`);
  }

  const data = await response.json();
  if (!Array.isArray(data.players)) {
    throw new Error("players.json must contain a players array.");
  }

  const searchParams = new URLSearchParams(window.location.search);
  const id = searchParams.get("player");
  const player = data.players.find((item) => item.id === id);
  if (!player) {
    profileMessage.textContent = "";
    profileError.hidden = false;
    return;
  }

  const gameReturn = searchParams.get("returnTo")?.match(/^game\.html\?game=(\d+)$/);
  if (gameReturn) {
    profileBackLink.href = `game.html?game=${gameReturn[1]}`;
    profileBackLink.textContent = "← Back to game summary";
  }

  document.title = `${player.name} | Marlboro // Holmdel Ice Hockey`;
  document.querySelector('meta[property="og:title"]')?.setAttribute("content", `${player.name} | Marlboro // Holmdel Ice Hockey`);
  document.querySelector('meta[property="og:description"]')?.setAttribute(
    "content",
    `${player.classYear || "2026–27"} · ${positionLabels[player.position] || "Player"} · #${player.number ?? "—"}`
  );
  if (player.photo) {
    document.querySelector('meta[property="og:image"]')?.setAttribute("content", player.photo);
  }
  document.querySelector("#profile-name").textContent = player.name;
  document.querySelector("#profile-number").textContent =
    Number.isInteger(player.number) ? String(player.number) : "—";
  document.querySelector("#profile-meta").textContent = [
    player.classYear || "Class not listed",
    positionLabels[player.position] || "Position not listed",
    Number.isInteger(player.number) ? `#${player.number}` : "Number not listed",
    player.captain ? (player.captain === "C" ? "Captain" : "Alternate captain") : ""
  ].filter(Boolean).join(" · ");

  const bio = typeof player.bio === "string" ? player.bio.trim() : "";
  const bioDetails = [player.classYear, positionLabels[player.position]].filter(Boolean);
  document.querySelector("#profile-bio").textContent = bio ||
    `Listed on the 2026–27 roster as a ${bioDetails.join(" ") || "player"} for Marlboro-Holmdel.`;

  const sourceLink = document.querySelector("#profile-source");
  if (player.source === null) {
    sourceLink.hidden = true;
  } else {
    sourceLink.href = player.source ||
      `https://highschoolsports.nj.com/player/${encodeURIComponent(player.id)}/boysicehockey/season/2026-2027`;
  }

  const captainBadge = document.querySelector("#profile-captain");
  if (player.captain) {
    captainBadge.textContent = player.captain;
    captainBadge.setAttribute("aria-label", player.captain === "C" ? "Captain" : "Alternate captain");
    captainBadge.hidden = false;
  }

  const photo = document.querySelector("#profile-photo");
  if (player.photo) {
    photo.src = player.photo;
    photo.alt = `${player.name} player photo`;
    photo.hidden = false;
    document.querySelector("#profile-art").classList.add("has-photo");
  }

  let hasStats = false;
  if (player.stats?.scoring) {
    addStatGroup("Scoring", {
      Goals: player.stats.scoring.goals,
      Assists: player.stats.scoring.assists,
      Points: player.stats.scoring.points,
      "Game-winning goals": player.stats.scoring.gameWinningGoals,
      "Even-strength goals": player.stats.scoring.evenStrengthGoals,
      "Power-play goals": player.stats.scoring.powerPlayGoals,
      "Shorthanded goals": player.stats.scoring.shortHandedGoals,
      "Overtime goals": player.stats.scoring.overtimeGoals
    });
    hasStats = true;
  }
  if (player.stats?.goaltending) {
    addStatGroup("Goaltending", {
      "Shots against": player.stats.goaltending.shotsAgainst,
      Saves: player.stats.goaltending.saves,
      "Goals against": player.stats.goaltending.goalsAgainst,
      "Save percentage": player.stats.goaltending.savePercentage,
      Shutouts: player.stats.goaltending.shutouts,
      "Games played": player.stats.goaltending.gamesPlayed
    });
    hasStats = true;
  }
  noProfileStats.hidden = hasStats;

  profile.hidden = false;
  profileMessage.textContent = "";
  loadPlayerGameLog(player).catch((error) => {
    console.error(error);
    profileGamesMessage.textContent = `Game log unavailable: ${error.message}`;
  });
}

loadPlayerProfile().catch((error) => {
  console.error(error);
  profileMessage.textContent = `Player profile unavailable: ${error.message}`;
});
