const statsMessage = document.querySelector("#stats-message");
const statsContent = document.querySelector("#stats-content");
const statsSpotlightGrid = document.querySelector("#stats-spotlight-grid");
const scoringRows = document.querySelector("#scoring-rows");
const goaltendingRows = document.querySelector("#goaltending-rows");
const teamLeaderGrid = document.querySelector("#team-leader-grid");
const statsLastUpdated = document.querySelector("#stats-last-updated");

function addCell(row, text) {
  const cell = document.createElement("td");
  cell.textContent = text ?? "—";
  row.append(cell);
  return cell;
}

function addPlayerLink(row, player) {
  const cell = document.createElement("td");
  const link = document.createElement("a");
  link.href = `player.html?player=${encodeURIComponent(player.id)}`;
  link.textContent = `#${player.number ?? "—"} ${player.name}`;
  cell.append(link);
  row.append(cell);
}

function makeSummaryTile(label, value, variant = "") {
  const tile = document.createElement("div");
  tile.className = `team-stat-tile${variant ? ` team-stat-tile--${variant}` : ""}`;
  const result = document.createElement("strong");
  result.textContent = value;
  const caption = document.createElement("span");
  caption.textContent = label;
  tile.append(result, caption);
  return tile;
}

function makeLeaderCard(label, value, player, rankingCategory) {
  const card = document.createElement("a");
  card.className = "team-leader-card";
  card.href = `leader.html?category=${encodeURIComponent(rankingCategory)}`;

  const image = document.createElement("img");
  image.src = player.photo;
  image.alt = "";

  const caption = document.createElement("span");
  caption.className = "team-leader-caption";

  const categoryLabel = document.createElement("span");
  categoryLabel.className = "team-leader-category";
  categoryLabel.textContent = label;

  const metric = document.createElement("strong");
  metric.className = "team-leader-value";
  metric.textContent = value;

  const name = document.createElement("span");
  name.className = "team-leader-name";
  name.textContent = `#${player.number ?? "—"} ${player.name}`;

  caption.append(categoryLabel, metric, name);
  card.append(image, caption);
  return card;
}

function findLeader(players, getValue) {
  return players
    .map((player) => ({ player, value: Number(getValue(player)) }))
    .filter(({ value }) => Number.isFinite(value))
    .sort((first, second) => second.value - first.value)[0];
}

async function loadStatsLastUpdated() {
  const response = await fetch("stats-meta.json", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Could not load stats-meta.json (${response.status}).`);
  }
  const metadata = await response.json();
  if (typeof metadata.lastUpdated !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(metadata.lastUpdated)) {
    throw new Error("stats-meta.json must contain a valid lastUpdated date.");
  }
  const [year, month, day] = metadata.lastUpdated.split("-").map(Number);
  const date = new Date(year, month - 1, day);
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) {
    throw new Error("stats-meta.json contains an invalid lastUpdated date.");
  }
  statsLastUpdated.textContent = `Stats last updated ${new Intl.DateTimeFormat(undefined, {
    dateStyle: "long"
  }).format(date)}.`;
}

function numericTotal(players, statKey) {
  return players.reduce((sum, player) => {
    const value = Number(player.stats?.scoring?.[statKey]);
    return sum + (Number.isFinite(value) ? value : 0);
  }, 0);
}

loadStatsLastUpdated().catch((error) => {
  console.error(error);
  statsLastUpdated.textContent = "Stats update date unavailable.";
});

async function loadTeamStats() {
  const [playersResponse, gamesResponse, scheduleResponse] = await Promise.all([
    fetch("players.json", { cache: "no-store" }),
    fetch("games.json", { cache: "no-store" }),
    fetch("schedule.html", { cache: "no-store" })
  ]);
  if (!playersResponse.ok) {
    throw new Error(`Could not load players.json (${playersResponse.status}).`);
  }
  if (!gamesResponse.ok) {
    throw new Error(`Could not load games.json (${gamesResponse.status}).`);
  }
  if (!scheduleResponse.ok) {
    throw new Error(`Could not load schedule.html (${scheduleResponse.status}).`);
  }

  const [data, gamesData, scheduleHtml] = await Promise.all([
    playersResponse.json(),
    gamesResponse.json(),
    scheduleResponse.text()
  ]);
  if (!Array.isArray(data.players)) {
    throw new Error("players.json must contain a players array.");
  }
  if (!Array.isArray(gamesData.games)) {
    throw new Error("games.json must contain a games array.");
  }

  const skaters = data.players.filter((player) => player.position === "F" || player.position === "D");
  const playersWithScoring = skaters.filter((player) => player.stats?.scoring);
  const leaderCategories = [
    {
      label: "Points leader",
      players: playersWithScoring,
      getValue: (player) => player.stats.scoring.points,
      formatValue: (value) => `${value} PTS`
    },
    {
      label: "Goals leader",
      players: playersWithScoring,
      getValue: (player) => player.stats.scoring.goals,
      formatValue: (value) => `${value} G`
    },
    {
      label: "Assists leader",
      players: playersWithScoring,
      getValue: (player) => player.stats.scoring.assists,
      formatValue: (value) => `${value} A`
    },
    {
      label: "Goaltending leader · SV%",
      players: data.players.filter((player) => player.stats?.goaltending),
      getValue: (player) => player.stats.goaltending.savePercentage,
      formatValue: (value) => `${value.toFixed(3).replace(/^0/, "")} SV%`
    }
  ];
  const goalies = data.players
    .filter((player) => player.position === "G")
    .sort((first, second) => first.number - second.number);
  const playersWithGoaltending = goalies.filter((player) => player.stats?.goaltending);
  const totalSaves = playersWithGoaltending.reduce((sum, player) => {
    const value = Number(player.stats.goaltending.saves);
    return sum + (Number.isFinite(value) ? value : 0);
  }, 0);
  const totalShots = playersWithGoaltending.reduce((sum, player) => {
    const value = Number(player.stats.goaltending.shotsAgainst);
    return sum + (Number.isFinite(value) ? value : 0);
  }, 0);
  const wins = gamesData.games.filter((game) => game.teamScore > game.opponentScore).length;
  const losses = gamesData.games.filter((game) => game.teamScore < game.opponentScore).length;
  const ties = gamesData.games.length - wins - losses;
  const record = ties ? `${wins}-${losses}-${ties}` : `${wins}-${losses}`;
  const goalsFor = gamesData.games.reduce((sum, game) => sum + Number(game.teamScore || 0), 0);
  const goalsAgainst = gamesData.games.reduce((sum, game) => sum + Number(game.opponentScore || 0), 0);
  let streakCount = 0;
  let streakType = "";
  for (const game of gamesData.games.slice().reverse()) {
    const outcome = game.teamScore === game.opponentScore
      ? "T"
      : game.teamScore > game.opponentScore ? "W" : "L";
    if (!streakType) streakType = outcome;
    if (outcome !== streakType) break;
    streakCount += 1;
  }
  const scheduleDocument = new DOMParser().parseFromString(scheduleHtml, "text/html");
  const gamesRemaining = scheduleDocument.querySelectorAll("#upcoming .schedule-game-card").length;

  const goalDifferential = goalsFor - goalsAgainst;
  statsSpotlightGrid.append(
    makeSummaryTile("Season record", record, "record"),
    makeSummaryTile("Winning streak", `${streakCount}${streakType}`, "streak"),
    makeSummaryTile("Goal differential", `${goalDifferential > 0 ? "+" : ""}${goalDifferential}`, "differential"),
    makeSummaryTile("Games remaining", String(gamesRemaining), "remaining")
  );

  document.querySelector("#team-stat-grid").append(
    makeSummaryTile("Goals", String(numericTotal(data.players, "goals"))),
    makeSummaryTile("Assists", String(numericTotal(data.players, "assists"))),
    makeSummaryTile("Points", String(numericTotal(data.players, "points"))),
    makeSummaryTile("Team save percentage", totalShots ? (totalSaves / totalShots).toFixed(3).replace(/^0/, "") : "—")
  );

  leaderCategories.forEach(({ label, players, getValue, formatValue }, index) => {
    const leader = findLeader(players, getValue);
    if (leader) {
      const category = ["points", "goals", "assists", "savePercentage"][index];
      teamLeaderGrid.append(makeLeaderCard(label, formatValue(leader.value), leader.player, category));
    }
  });

  skaters
    .slice()
    .sort((a, b) => {
      const aPoints = Number(a.stats?.scoring?.points);
      const bPoints = Number(b.stats?.scoring?.points);
      const pointDifference = (Number.isFinite(bPoints) ? bPoints : 0) - (Number.isFinite(aPoints) ? aPoints : 0);
      if (pointDifference !== 0) return pointDifference;
      return (a.number ?? Number.MAX_SAFE_INTEGER) - (b.number ?? Number.MAX_SAFE_INTEGER);
    })
    .forEach((player) => {
      const row = document.createElement("tr");
      addPlayerLink(row, player);
      addCell(row, player.position || "—");
      const stats = player.stats?.scoring;
      addCell(row, stats?.goals);
      addCell(row, stats?.assists);
      addCell(row, stats?.points);
      addCell(row, stats?.gameWinningGoals);
      scoringRows.append(row);
    });

  goalies.forEach((player) => {
    const row = document.createElement("tr");
    addPlayerLink(row, player);
    const stats = player.stats?.goaltending;
    addCell(row, stats?.shotsAgainst);
    addCell(row, stats?.saves);
    addCell(row, stats?.goalsAgainst);
    addCell(row, stats?.savePercentage);
    addCell(row, stats?.shutouts);
    addCell(row, stats?.gamesPlayed);
    goaltendingRows.append(row);
  });

  statsContent.hidden = false;
  statsMessage.textContent = "";
}

loadTeamStats().catch((error) => {
  console.error(error);
  statsMessage.textContent = `Stats unavailable: ${error.message}`;
});
