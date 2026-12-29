const scheduleFilters = document.querySelectorAll(".schedule-filter");
const upcomingCards = [...document.querySelectorAll("#upcoming .schedule-game-card")];
const calendarButton = document.querySelector("#download-calendar");

document.querySelectorAll(".opponent-logo[data-colors]").forEach((logo) => {
  const [primary, accent] = logo.dataset.colors.split(",");
  logo.style.setProperty("--logo-primary", primary);
  logo.style.setProperty("--logo-accent", accent);
});

function applyScheduleFilter(selectedFilter) {
  scheduleFilters.forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.filter === selectedFilter));
  });

  upcomingCards.forEach((card) => {
    card.hidden = selectedFilter !== "all" && card.dataset.site !== selectedFilter;
  });
}

scheduleFilters.forEach((button) => {
  button.addEventListener("click", () => applyScheduleFilter(button.dataset.filter));
});

function parseTime(timeText) {
  const match = timeText?.match(/^(\d{1,2})(:(\d{2}))?\s*(am|pm)$/i);
  if (!match) return { hour: 0, minute: 0 };
  let hour = Number(match[1]);
  const minute = Number(match[3] || 0);
  if (match[4].toLowerCase() === "pm" && hour !== 12) hour += 12;
  if (match[4].toLowerCase() === "am" && hour === 12) hour = 0;
  return { hour, minute };
}

function formatCalendarDate(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}${pad(date.getMonth() + 1)}${pad(date.getDate())}T${pad(date.getHours())}${pad(date.getMinutes())}00`;
}

calendarButton?.addEventListener("click", () => {
  const events = upcomingCards.map((card) => {
    const opponent = card.querySelector("h3")?.textContent.trim() || "Opponent";
    const site = card.dataset.site === "away" ? "Away" : "Home";
    const isoDate = card.dataset.iso;
    const { hour, minute } = parseTime(card.dataset.time);
    const start = new Date(`${isoDate}T${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}:00`);
    const end = new Date(start.getTime() + 90 * 60 * 1000);
    const venueLink = card.querySelector(".venue-link");
    const venue = card.dataset.venue === "Venue TBD" ? "" : card.dataset.venue;
    const description = `${site} game against ${opponent}.${venue ? ` Venue: ${venue}.` : " Venue details are not listed."}`;

    return [
      "BEGIN:VEVENT",
      `UID:${card.dataset.sourceGameId}@marlborohockey`,
      `DTSTART:${formatCalendarDate(start)}`,
      `DTEND:${formatCalendarDate(end)}`,
      `SUMMARY:Marlboro-Holmdel vs ${opponent}`,
      ...(venue ? [`LOCATION:${venue}`] : []),
      `DESCRIPTION:${description}${venueLink ? ` ${venueLink.href}` : ""}`,
      "END:VEVENT"
    ].join("\r\n");
  });

  const calendar = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Marlboro-Holmdel Hockey//Schedule//EN",
    "CALSCALE:GREGORIAN",
    ...events,
    "END:VCALENDAR"
  ].join("\r\n");

  const blob = new Blob([calendar], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "marlboro-holmdel-2026-27.ics";
  link.click();
  URL.revokeObjectURL(url);
});
