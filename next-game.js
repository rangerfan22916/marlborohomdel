const banner = document.querySelector("#next-game-banner");
const title = document.querySelector("#next-game-title");
const details = document.querySelector("#next-game-details");
const countdown = document.querySelector("#next-game-countdown");

async function loadNextGame() {
  const response = await fetch("schedule.html", { cache: "no-store" });
  if (!response.ok) throw new Error(`Could not load schedule.html (${response.status}).`);
  const html = await response.text();
  const documentFragment = new DOMParser().parseFromString(html, "text/html");
  const cards = [...documentFragment.querySelectorAll("#upcoming .schedule-game-card")];
  const now = new Date();

  const games = cards.map((card) => {
    const timeText = card.dataset.time || "";
    const timeMatch = timeText.match(/^(\d{1,2})(:(\d{2}))?\s*(am|pm)$/i);
    let hour = 0;
    let minute = 0;
    if (timeMatch) {
      hour = Number(timeMatch[1]);
      minute = Number(timeMatch[3] || 0);
      if (timeMatch[4].toLowerCase() === "pm" && hour !== 12) hour += 12;
      if (timeMatch[4].toLowerCase() === "am" && hour === 12) hour = 0;
    }
    const date = new Date(`${card.dataset.iso}T${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}:00`);
    const opponent = card.querySelector("h3")?.textContent.trim() || "Opponent";
    const site = card.dataset.site === "away" ? "Away" : "Home";
    return { date, opponent, site, timeText, id: card.dataset.sourceGameId };
  }).filter((game) => !Number.isNaN(game.date.valueOf()));

  const nextGame = games.find((game) => game.date >= now) || games[0];
  if (!nextGame) return;

  title.textContent = `${nextGame.site === "Home" ? "vs" : "at"} ${nextGame.opponent}`;
  details.textContent = `${nextGame.date.toLocaleDateString(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric"
  })} · ${nextGame.timeText} · ${nextGame.site}`;
  document.querySelector("#next-game-link").href =
    `schedule.html#upcoming`;
  banner.hidden = false;

  function updateCountdown() {
    const remaining = nextGame.date.getTime() - Date.now();
    if (remaining <= 0) {
      countdown.textContent = "Game time";
      return;
    }
    const days = Math.floor(remaining / 86400000);
    const hours = Math.floor((remaining % 86400000) / 3600000);
    const minutes = Math.floor((remaining % 3600000) / 60000);
    countdown.textContent = days > 0
      ? `${days}d ${hours}h`
      : `${hours}h ${minutes}m`;
  }

  updateCountdown();
  window.setInterval(updateCountdown, 60000);
}

loadNextGame().catch((error) => {
  console.error(error);
  banner.hidden = true;
});
