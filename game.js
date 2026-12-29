const gameMessage = document.querySelector("#game-message");
const gameDetails = document.querySelector("#game-details");
const gameError = document.querySelector("#game-error");
const summary = document.querySelector("#game-summary");
const periodRows = document.querySelector("#period-score-rows");
const scoringRows = document.querySelector("#game-scoring-rows");
const goaltendingRows = document.querySelector("#game-goaltending-rows");

function addCell(row, value) {
  const cell = document.createElement("td");
  cell.textContent = String(value);
  row.append(cell);
}

function addPlayerCell(row, name, playersByName, playersById, gameId) {
  const cell = document.createElement("td");
  const playerId = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const player = playersByName.get(name) || playersById.get(playerId);
  if (player) {
    const link = document.createElement("a");
    const params = new URLSearchParams({
      player: player.id,
      returnTo: `game.html?game=${gameId}`
    });
    link.href = `player.html?${params}`;
    link.textContent = name;
    cell.append(link);
  } else {
    cell.textContent = name;
  }
  row.append(cell);
}

function makeSummaryTile(label, value) {
  const tile = document.createElement("div");
  tile.className = "team-stat-tile";
  const result = document.createElement("strong");
  result.textContent = value;
  const caption = document.createElement("span");
  caption.textContent = label;
  tile.append(result, caption);
  return tile;
}

function showGame(game, players) {
  const playersByName = new Map(players.map((player) => [player.name, player]));
  const playersById = new Map(players.map((player) => [player.id, player]));

  document.title = `${game.opponent} | Marlboro // Holmdel Ice Hockey`;
  document.querySelector('meta[property="og:title"]')?.setAttribute("content", `${game.opponent} | Marlboro // Holmdel Ice Hockey`);
  document.querySelector('meta[property="og:description"]')?.setAttribute(
    "content",
    `Marlboro-Holmdel ${game.teamScore}, ${game.opponent} ${game.opponentScore} · ${game.date}`
  );
  document.querySelector("#game-date").textContent = `2026–27 · ${game.date}`;
  document.querySelector("#game-title").textContent = game.opponent;
  document.querySelector("#game-location").textContent = `${game.site === "vs" ? "Home" : "Away"} · ${game.site} ${game.opponent}`;
  document.querySelector("#team-score").textContent = game.teamScore;
  document.querySelector("#opponent-label").textContent = game.opponent;
  document.querySelector("#opponent-score").textContent = game.opponentScore;
  document.querySelector("#game-result").textContent =
    `Final · ${game.teamScore > game.opponentScore ? "Win" : "Loss"}`;

  const totalSaves = game.goalies.reduce((sum, goalie) => sum + goalie[2], 0);
  const totalShotsAgainst = game.goalies.reduce((sum, goalie) => sum + goalie[1], 0);
  summary.append(
    makeSummaryTile("Mustangs shots on goal", String(game.teamShots)),
    makeSummaryTile("Opponent shots on goal", String(game.opponentShots)),
    makeSummaryTile("Mustangs saves", String(totalSaves)),
    makeSummaryTile("Team save percentage", totalShotsAgainst ? (totalSaves / totalShotsAgainst).toFixed(3).replace(/^0/, "") : "—")
  );

  game.periods.forEach(([period, teamGoals, opponentGoals]) => {
    const row = document.createElement("tr");
    addCell(row, period);
    addCell(row, teamGoals);
    addCell(row, opponentGoals);
    periodRows.append(row);
  });

  game.scoring.forEach(([player, goals, assists]) => {
    const row = document.createElement("tr");
    addPlayerCell(row, player, playersByName, playersById, game.id);
    addCell(row, goals);
    addCell(row, assists);
    addCell(row, goals + assists);
    scoringRows.append(row);
  });

  game.goalies.forEach(([player, shotsAgainst, saves, goalsAgainst, savePercentage]) => {
    const row = document.createElement("tr");
    addPlayerCell(row, player, playersByName, playersById, game.id);
    addCell(row, shotsAgainst);
    addCell(row, saves);
    addCell(row, goalsAgainst);
    addCell(row, savePercentage);
    goaltendingRows.append(row);
  });

  gameDetails.hidden = false;
  gameMessage.textContent = "";
}

async function loadGame() {
  const id = new URLSearchParams(window.location.search).get("game");
  if (!id) {
    gameMessage.textContent = "";
    gameError.hidden = false;
    return;
  }

  const [gamesResponse, playersResponse] = await Promise.all([
    fetch("games.json"),
    fetch("players.json")
  ]);
  if (!gamesResponse.ok) {
    throw new Error(`Could not load games.json (${gamesResponse.status}).`);
  }
  if (!playersResponse.ok) {
    throw new Error(`Could not load players.json (${playersResponse.status}).`);
  }

  const [gamesData, playersData] = await Promise.all([
    gamesResponse.json(),
    playersResponse.json()
  ]);
  if (!Array.isArray(gamesData.games)) {
    throw new Error("games.json must contain a games array.");
  }
  if (!Array.isArray(playersData.players)) {
    throw new Error("players.json must contain a players array.");
  }

  const game = gamesData.games.find((item) => item.id === id);
  if (!game) {
    gameMessage.textContent = "";
    gameError.hidden = false;
    return;
  }

  showGame(game, playersData.players);
}

loadGame().catch((error) => {
  console.error(error);
  gameMessage.textContent = `Game stats unavailable: ${error.message}`;
});
