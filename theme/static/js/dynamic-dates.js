(function () {
  function getLondonDateInfo(now) {
    try {
      const parts = new Intl.DateTimeFormat("en-GB", {
        timeZone: "Europe/London",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
      }).formatToParts(now);

      const lookup = {};
      for (const part of parts) {
        if (part.type !== "literal") {
          lookup[part.type] = part.value;
        }
      }

      if (lookup.year && lookup.month && lookup.day) {
        return {
          year: lookup.year,
          isoDate: `${lookup.year}-${lookup.month}-${lookup.day}`,
        };
      }
    } catch (_) {
      // Fall back to the browser's local clock if Europe/London is unavailable.
    }

    const year = String(now.getFullYear());
    const month = String(now.getMonth() + 1).padStart(2, "0");
    const day = String(now.getDate()).padStart(2, "0");
    return {
      year,
      isoDate: `${year}-${month}-${day}`,
    };
  }

  function updateDynamicDates() {
    const today = getLondonDateInfo(new Date());

    document.querySelectorAll("[data-current-year]").forEach((el) => {
      el.textContent = today.year;
    });

    document.querySelectorAll(".event-list--upcoming").forEach((list) => {
      let visibleCount = 0;

      list.querySelectorAll(".event-card[data-event-date]").forEach((card) => {
        const eventDate = card.dataset.eventDate;
        const isUpcoming = eventDate >= today.isoDate;
        const isToday = eventDate === today.isoDate;

        card.hidden = !isUpcoming;

        const todayBadge = card.querySelector(".event-today-badge");
        if (todayBadge) {
          card.classList.toggle("event-card--istoday", isToday);
          todayBadge.hidden = !isToday;
        }

        if (isUpcoming) {
          visibleCount += 1;
        }
      });

      const notice = list.querySelector(".no-posts-notice");
      if (notice) {
        notice.hidden = visibleCount > 0;
      }
    });

    document.querySelectorAll(".event-list--archive").forEach((list) => {
      const maxPast = Number.parseInt(list.dataset.maxPast, 10) || 5;
      let shownCount = 0;

      list.querySelectorAll(".event-card--past").forEach((card) => {
        const eventDate = card.dataset.eventDate;
        const isPast = !eventDate || eventDate < today.isoDate;

        if (isPast && shownCount < maxPast) {
          card.hidden = false;
          shownCount += 1;
        } else {
          card.hidden = true;
        }
      });

      const notice = list.querySelector(".no-posts-notice");
      if (notice) {
        notice.hidden = shownCount > 0;
      }
    });
  }

  updateDynamicDates();
})();
