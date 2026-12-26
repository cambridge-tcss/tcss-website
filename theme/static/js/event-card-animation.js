const mobileViewport = window.matchMedia("(max-width: 48rem)");
const CARD_SELECTOR = ".event-card--upcoming, .blog-summary-card";
const VISIBILITY_THRESHOLDS = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1];
const MIN_VISIBLE_SCORE = 0.5;
const SCORE_TIE_EPSILON = 0.01;

let eventCardObserver;
let observerReady = false;

function getCardVisibilityScore(card, viewportHeight) {
  if (card.hidden || viewportHeight <= 0) {
    return 0;
  }

  const rect = card.getBoundingClientRect();
  if (rect.height <= 0) {
    return 0;
  }

  const visibleTop = Math.max(0, rect.top);
  const visibleBottom = Math.min(viewportHeight, rect.bottom);
  const visibleHeight = Math.max(0, visibleBottom - visibleTop);
  const ratio = visibleHeight / rect.height;
  const viewportShare = visibleHeight / viewportHeight;
  const score = Math.max(ratio, viewportShare);

  return score >= MIN_VISIBLE_SCORE ? score : 0;
}

function getDistanceToViewportCenter(card, viewportHeight) {
  const rect = card.getBoundingClientRect();
  const cardCenter = rect.top + rect.height / 2;
  return Math.abs(cardCenter - viewportHeight / 2);
}

function pickActiveCard(visibleCards) {
  const viewportHeight = window.innerHeight || document.documentElement.clientHeight || 0;
  let activeCard = null;
  let bestScore = 0;
  let bestDistance = Infinity;

  visibleCards.forEach((card) => {
    const score = getCardVisibilityScore(card, viewportHeight);
    if (score === 0) {
      return;
    }

    const distance = getDistanceToViewportCenter(card, viewportHeight);
    const isBetterScore = score > bestScore + SCORE_TIE_EPSILON;
    const isTiedAndCloser =
      Math.abs(score - bestScore) <= SCORE_TIE_EPSILON && distance < bestDistance;

    if (!activeCard || isBetterScore || isTiedAndCloser) {
      activeCard = card;
      bestScore = score;
      bestDistance = distance;
    }
  });

  return activeCard;
}

function updateEventCardObserver() {
  if (eventCardObserver) {
    eventCardObserver.disconnect();
    eventCardObserver = undefined;
  }

  const eventCards = document.querySelectorAll(CARD_SELECTOR);
  if (!mobileViewport.matches || !("IntersectionObserver" in window) || eventCards.length === 0) {
    eventCards.forEach((card) => card.classList.remove("animated"));
    return;
  }

  const visibleCards = new Set();

  eventCardObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting && !entry.target.hidden) {
          visibleCards.add(entry.target);
        } else {
          visibleCards.delete(entry.target);
        }
      });

      const activeCard = pickActiveCard(visibleCards);
      eventCards.forEach((card) => {
        card.classList.toggle("animated", card === activeCard);
      });
    },
    { threshold: VISIBILITY_THRESHOLDS }
  );

  eventCards.forEach((card) => eventCardObserver.observe(card));
}

function startEventCardAnimation() {
  observerReady = true;
  updateEventCardObserver();
}

mobileViewport.addEventListener("change", () => {
  if (observerReady) {
    updateEventCardObserver();
  }
});

if (typeof window.requestAnimationFrame === "function") {
  // Wait two animation frames so initial paint completes before adding .animated,
  // preserving the 0.4s entrance transition without blocking on window.load.
  window.requestAnimationFrame(() => {
    window.requestAnimationFrame(startEventCardAnimation);
  });
} else {
  startEventCardAnimation();
}
