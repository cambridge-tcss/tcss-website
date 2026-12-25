import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SCRIPT_PATH = path.resolve(__dirname, "../theme/static/js/dynamic-dates.js");
const SCRIPT_SOURCE = fs.readFileSync(SCRIPT_PATH, "utf8");

function makeClassList(initialClasses = []) {
  const set = new Set(initialClasses);
  return {
    add(...tokens) {
      for (const token of tokens) set.add(token);
    },
    remove(...tokens) {
      for (const token of tokens) set.delete(token);
    },
    toggle(token, force) {
      if (force === undefined) {
        if (set.has(token)) {
          set.delete(token);
          return false;
        }
        set.add(token);
        return true;
      }
      if (force) {
        set.add(token);
        return true;
      }
      set.delete(token);
      return false;
    },
    contains(token) {
      return set.has(token);
    },
  };
}

function makeElement({
  dataset = {},
  hidden = false,
  classes = [],
  textContent = "",
  children = {},
} = {}) {
  return {
    dataset: { ...dataset },
    hidden,
    classList: makeClassList(classes),
    textContent,
    querySelector(selector) {
      if (selector === ".event-today-badge") return children.todayBadge ?? null;
      if (selector === ".no-posts-notice") return children.notice ?? null;
      return null;
    },
    querySelectorAll(selector) {
      if (selector === ".event-card[data-event-date]") {
        return (children.cards ?? []).filter(
          (card) => card.dataset.eventDate !== undefined
        );
      }
      if (selector === ".event-card--past") {
        return children.cards ?? [];
      }
      return [];
    },
  };
}

function makeUpcomingCard(dateStr, { hidden = false, isTodayAtBuild = false, withBadge = true } = {}) {
  const todayBadge = withBadge
    ? makeElement({ hidden: !isTodayAtBuild, classes: ["event-today-badge"] })
    : null;
  const card = makeElement({
    dataset: dateStr ? { eventDate: dateStr } : {},
    hidden,
    classes: isTodayAtBuild ? ["event-card", "event-card--upcoming", "event-card--istoday"] : ["event-card", "event-card--upcoming"],
    children: { todayBadge },
  });
  return { card, todayBadge };
}

function makePastCard(dateStr, { hidden = false } = {}) {
  return makeElement({
    dataset: dateStr ? { eventDate: dateStr } : {},
    hidden,
    classes: ["event-card", "event-card--past"],
  });
}

function runDynamicDates({
  nowIso,
  yearEls = [],
  upcomingLists = [],
  archiveLists = [],
  brokenIntl = false,
} = {}) {
  const RealDate = Date;
  function FakeDate(...args) {
    if (args.length === 0) {
      return new RealDate(nowIso);
    }
    return new RealDate(...args);
  }
  FakeDate.now = () => new RealDate(nowIso).getTime();
  FakeDate.UTC = RealDate.UTC;
  FakeDate.parse = RealDate.parse;
  FakeDate.prototype = RealDate.prototype;

  const document = {
    querySelectorAll(selector) {
      if (selector === "[data-current-year]") return yearEls;
      if (selector === ".event-list--upcoming") return upcomingLists;
      if (selector === ".event-list--archive") return archiveLists;
      return [];
    },
  };

  const intlImpl = brokenIntl
    ? {
        DateTimeFormat() {
          throw new Error("Intl.DateTimeFormat unavailable");
        },
      }
    : Intl;

  vm.runInNewContext(SCRIPT_SOURCE, {
    document,
    Date: FakeDate,
    Intl: intlImpl,
  });
}

test("upcoming list classifies past, today (including multiple), and future cards", () => {
  const expiredTodayAtBuild = makeUpcomingCard("2026-11-19", {
    hidden: false,
    isTodayAtBuild: true,
  });
  const nowTodayA = makeUpcomingCard("2026-11-20", {
    hidden: false,
    isTodayAtBuild: false,
  });
  const nowTodayB = makeUpcomingCard("2026-11-20", {
    hidden: false,
    isTodayAtBuild: false,
  });
  const futureCard = makeUpcomingCard("2026-11-28", {
    hidden: false,
    isTodayAtBuild: false,
  });
  const notice = makeElement({ hidden: true, classes: ["no-posts-notice"] });

  const upcomingList = makeElement({
    classes: ["event-list", "event-list--upcoming"],
    children: {
      cards: [
        expiredTodayAtBuild.card,
        nowTodayA.card,
        nowTodayB.card,
        futureCard.card,
      ],
      notice,
    },
  });

  runDynamicDates({
    nowIso: "2026-11-20T12:00:00Z",
    upcomingLists: [upcomingList],
  });

  assert.equal(expiredTodayAtBuild.card.hidden, true);
  assert.equal(expiredTodayAtBuild.card.classList.contains("event-card--istoday"), false);
  assert.equal(expiredTodayAtBuild.todayBadge.hidden, true);

  for (const item of [nowTodayA, nowTodayB]) {
    assert.equal(item.card.hidden, false);
    assert.equal(item.card.classList.contains("event-card--istoday"), true);
    assert.equal(item.todayBadge.hidden, false);
  }

  assert.equal(futureCard.card.hidden, false);
  assert.equal(futureCard.card.classList.contains("event-card--istoday"), false);
  assert.equal(futureCard.todayBadge.hidden, true);

  assert.equal(notice.hidden, true);
});

test("upcoming list reveals no-posts-notice when all events have passed or list is empty", () => {
  const pastA = makeUpcomingCard("2026-11-10");
  const pastB = makeUpcomingCard("2026-11-15");
  const expiredNotice = makeElement({ hidden: true, classes: ["no-posts-notice"] });
  const expiredList = makeElement({
    children: { cards: [pastA.card, pastB.card], notice: expiredNotice },
  });

  const emptyNotice = makeElement({ hidden: false, classes: ["no-posts-notice"] });
  const emptyList = makeElement({
    children: { cards: [], notice: emptyNotice },
  });

  runDynamicDates({
    nowIso: "2026-11-20T12:00:00Z",
    upcomingLists: [expiredList, emptyList],
  });

  assert.equal(pastA.card.hidden, true);
  assert.equal(pastB.card.hidden, true);
  assert.equal(expiredNotice.hidden, false);
  assert.equal(emptyNotice.hidden, false);
});

test("event_index upcoming cards without .event-today-badge do not throw or get istoday class", () => {
  const todayNoBadge = makeUpcomingCard("2026-11-20", { withBadge: false });
  const pastNoBadge = makeUpcomingCard("2026-11-19", { withBadge: false });
  const notice = makeElement({ hidden: true, classes: ["no-posts-notice"] });
  const list = makeElement({
    children: { cards: [pastNoBadge.card, todayNoBadge.card], notice },
  });

  runDynamicDates({
    nowIso: "2026-11-20T12:00:00Z",
    upcomingLists: [list],
  });

  assert.equal(pastNoBadge.card.hidden, true);
  assert.equal(todayNoBadge.card.hidden, false);
  assert.equal(todayNoBadge.card.classList.contains("event-card--istoday"), false);
  assert.equal(notice.hidden, true);
});

test("archive list enforces 5-item cap, keeps today/future hidden, and rolls over newly-past events", () => {
  const future = makePastCard("2026-11-28", { hidden: true });
  const today = makePastCard("2026-11-20", { hidden: true });
  const newlyPast1 = makePastCard("2026-11-19", { hidden: true });
  const newlyPast2 = makePastCard("2026-11-18", { hidden: true });
  const oldPast1 = makePastCard("2026-11-13", { hidden: false });
  const oldPast2 = makePastCard("2026-11-06", { hidden: false });
  const oldPast3 = makePastCard("2026-10-23", { hidden: false });
  const oldPast4 = makePastCard("2026-10-16", { hidden: false });
  const oldPast5 = makePastCard("2026-10-09", { hidden: false });
  const notice = makeElement({ hidden: true, classes: ["no-posts-notice"] });

  const archiveList = makeElement({
    dataset: { maxPast: "5" },
    children: {
      cards: [
        future,
        today,
        newlyPast1,
        newlyPast2,
        oldPast1,
        oldPast2,
        oldPast3,
        oldPast4,
        oldPast5,
      ],
      notice,
    },
  });

  runDynamicDates({
    nowIso: "2026-11-20T12:00:00Z",
    archiveLists: [archiveList],
  });

  assert.equal(future.hidden, true);
  assert.equal(today.hidden, true);
  assert.deepEqual(
    archiveList.querySelectorAll(".event-card--past").map((c) => c.hidden),
    [true, true, false, false, false, false, false, true, true]
  );
  assert.equal(notice.hidden, true);
});

test("archive list caps at 5 when >5 upcoming events expire and handles empty/custom-cap/dateless", () => {
  const sevenExpired = Array.from({ length: 7 }, (_, i) =>
    makePastCard(`2026-11-${String(20 - i).padStart(2, "0")}`, { hidden: true })
  );
  const sevenNotice = makeElement({ hidden: false });
  const sevenList = makeElement({
    dataset: { maxPast: "5" },
    children: { cards: sevenExpired, notice: sevenNotice },
  });

  const dateless = makePastCard(undefined, { hidden: true });
  const custom1 = makePastCard("2026-10-10", { hidden: false });
  const custom2 = makePastCard("2026-10-05", { hidden: false });
  const customNotice = makeElement({ hidden: true });
  const customList = makeElement({
    dataset: { maxPast: "2" },
    children: { cards: [custom1, dateless, custom2], notice: customNotice },
  });

  const emptyNotice = makeElement({ hidden: false });
  const emptyList = makeElement({
    dataset: { maxPast: "invalid" },
    children: { cards: [], notice: emptyNotice },
  });

  runDynamicDates({
    nowIso: "2026-12-01T12:00:00Z",
    archiveLists: [sevenList, customList, emptyList],
  });

  assert.deepEqual(
    sevenExpired.map((c) => c.hidden),
    [false, false, false, false, false, true, true]
  );
  assert.equal(sevenNotice.hidden, true);

  assert.deepEqual(
    [custom1.hidden, dateless.hidden, custom2.hidden],
    [false, false, true]
  );
  assert.equal(customNotice.hidden, true);

  assert.equal(emptyNotice.hidden, false);
});

test("respects Europe/London BST midnight and New Year rollover", () => {
  const bstPast = makeUpcomingCard("2026-07-01");
  const bstToday = makeUpcomingCard("2026-07-02");
  const bstList = makeElement({
    children: { cards: [bstPast.card, bstToday.card] },
  });
  const yearEl = makeElement({ textContent: "2026" });

  // 23:30 UTC on 2026-07-01 is 00:30 BST on 2026-07-02 in Europe/London
  runDynamicDates({
    nowIso: "2026-07-01T23:30:00Z",
    yearEls: [yearEl],
    upcomingLists: [bstList],
  });

  assert.equal(bstPast.card.hidden, true);
  assert.equal(bstToday.card.hidden, false);
  assert.equal(bstToday.card.classList.contains("event-card--istoday"), true);
  assert.equal(yearEl.textContent, "2026");

  // 23:59:59 UTC on 2026-12-31 is still 2026 in GMT
  runDynamicDates({
    nowIso: "2026-12-31T23:59:59Z",
    yearEls: [yearEl],
  });
  assert.equal(yearEl.textContent, "2026");

  // 00:00:01 UTC on 2027-01-01 rolls over to 2027
  runDynamicDates({
    nowIso: "2027-01-01T00:00:01Z",
    yearEls: [yearEl],
  });
  assert.equal(yearEl.textContent, "2027");
});

test("falls back to local Date when Intl.DateTimeFormat throws and handles pages without event lists", () => {
  const yearEl = makeElement({ textContent: "2026" });
  const card = makeUpcomingCard("2027-05-01");
  const list = makeElement({ children: { cards: [card.card] } });

  runDynamicDates({
    nowIso: "2027-05-01T12:00:00Z",
    yearEls: [yearEl],
    upcomingLists: [list],
    brokenIntl: true,
  });

  assert.match(yearEl.textContent, /^\d{4}$/);
  assert.equal(yearEl.textContent, "2027");

  // Pages with no event lists (e.g. About, Blog) should not throw
  runDynamicDates({
    nowIso: "2028-02-15T12:00:00Z",
    yearEls: [yearEl],
  });
  assert.equal(yearEl.textContent, "2028");
});
