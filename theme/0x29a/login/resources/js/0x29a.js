// The main page's motion on Keycloak's login pages. The realm name is typed
// in behind a glowing cursor while the box opens; once it has, the page
// title is typed, then the box's rows appear one after another with their
// labels, links and buttons typed in. A click on the page background ripples
// from the pointer, and any click or key press finishes the whole intro at
// once. A click only presses a button, follows a link or ticks a box once
// what it lands on has been fully shown for a moment; until then it only
// skips the intro.
// Ported from dummypage's src/common/scripts (typer.ts, intro.ts, rippler.ts,
// util.ts). Keycloak loads this as a classic script in <head>.
(() => {
  "use strict";

  const TYPE_TIME = 0x29a; // ms to type one whole text, as on the main page
  const ROW_STAGGER = 0x29a / 4; // ms between two rows starting to appear
  // ms a part of the page must have been fully shown, and left alone by
  // swallowed clicks, before a click on it goes through. A skip makes the
  // box jump open under the pointer, so a quick next click would otherwise
  // press whatever appeared there, such as the sign-in button.
  const CLICK_GRACE = 0x29a / 2;

  const root = document.documentElement;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // Hands the box's content over from 0x29a.css's plain fade to this script.
  if (!reducedMotion) root.classList.add("x29a-js");

  const pendingSleeps = new Set();
  let skipped = false;

  // The parts of the page a click can land on, each shown at its own time:
  // every row of the box, and the rest of the page (the home button, the
  // box's header), which moves until the box has opened. settledAt is when
  // the part was last fully shown and still (performance.now() time,
  // Infinity until then); quietUntil is pushed on by every click on it that
  // only skipped, so clicking again and again never gets through.
  const newPart = () => ({ settledAt: Infinity, quietUntil: -Infinity });
  const pagePart = newPart();
  const rowParts = new Map(); // row element -> part
  function settle(part, time = performance.now()) {
    part.settledAt = Math.min(part.settledAt, time);
  }

  const sleep = (ms) =>
    new Promise((resolve) => {
      if (skipped || ms <= 0) {
        resolve();
        return;
      }
      const timeout = window.setTimeout(done, ms);
      function done() {
        window.clearTimeout(timeout);
        pendingSleeps.delete(done);
        resolve();
      }
      pendingSleeps.add(done);
    });

  // Replaces a plain-text element's content with hidden letters, keeping
  // the text whole for screen readers. A prefix is typed first, dimmed, and
  // not read out. Returns null for markup it must not touch, such as an
  // HTML realm name.
  function prepare(element, prefix = "") {
    if (!element || element.children.length > 0) return null;
    const text = element.textContent.trim();
    if (!text) return null;

    const spoken = document.createElement("span");
    spoken.className = "pf-v5-screen-reader";
    spoken.textContent = text;

    const typed = document.createElement("span");
    typed.className = "x29a-typed";
    typed.setAttribute("aria-hidden", "true");
    // Each word's letters sit in an unbreakable .x29a-word, so lines break
    // only at spaces, as in the finished text. Otherwise a browser may break
    // a word between its typed and untyped letters (Firefox on Android did),
    // and the word jumps to the next line once it is typed too far.
    let word = null;
    const letters = Array.from(prefix + text, (letter, index) => {
      const span = document.createElement("span");
      span.className = "x29a-letter";
      span.textContent = letter;
      if (index < prefix.length) span.classList.add("x29a-prefix");
      if (/\s/.test(letter)) {
        word = null;
        typed.append(span);
      } else {
        if (!word) {
          word = document.createElement("span");
          word.className = "x29a-word";
          typed.append(word);
        }
        word.append(span);
      }
      return span;
    });

    element.replaceChildren(spoken, typed);
    return letters;
  }

  // The cursor is drawn over the letter it sits on (.x29a-cursor in
  // 0x29a.css) rather than replacing it: a "|" in the text is a line-break
  // opportunity, so on narrow screens a word being typed would split across
  // lines and then jump down whole once the cursor had left it.
  async function type(letters) {
    const timeout = TYPE_TIME / letters.length;
    for (const span of letters) {
      if (skipped) break;
      span.classList.add("x29a-cursor", "glow", "show");
      await sleep(timeout);
      span.classList.remove("x29a-cursor");
    }
    // A skip ends the loop early: show the rest at once.
    letters.forEach((span) => {
      span.classList.remove("x29a-cursor");
      span.classList.add("show");
    });
  }

  // The box's rows in document order: each form group (label, control and
  // error together) and each other block. Containers without text of their
  // own, such as the form and its wrappers, are split into their children.
  const ROW_SELECTOR = ".pf-v5-c-form__group, .pf-v5-c-alert, .pf-v5-c-data-list, ul, ol, p";
  function rowsOf(container) {
    return Array.from(container.children).flatMap((child) => {
      // The header holds the title, which is typed on its own first.
      if (child.matches("script, style, input[type=hidden], .pf-v5-c-login__main-header")) return [];
      const ownText = Array.from(child.childNodes).some(
        (node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim(),
      );
      const splittable =
        child.matches("div, form, section, nav") && !child.matches(ROW_SELECTOR) && !ownText;
      return splittable && child.children.length > 0 ? rowsOf(child) : [child];
    });
  }

  // A row's plain-text pieces worth typing: labels, links, buttons, messages.
  function textsOf(row) {
    const candidates = [row, ...row.querySelectorAll("*")];
    return candidates
      .filter(
        (element) =>
          element.children.length === 0 &&
          element.textContent.trim() &&
          !element.matches("script, style, option, textarea, .kc-tooltip-text, .pf-v5-screen-reader"),
      )
      .map((element) => prepare(element))
      .filter(Boolean);
  }

  // The layers behind the page's content, as in dummypage's rippler.ts: a
  // click that lands directly on one of these ripples; a click on content
  // (the box, the heading, the home button) does not.
  const BACKGROUND_SELECTOR =
    "html, body, .pf-v5-c-login, .pf-v5-c-login__container, #kc-header, .kc-0x29a-home";

  function ripple(x, y) {
    const element = document.createElement("div");
    element.className = "x29a-ripple";
    element.addEventListener("animationend", () => element.remove());
    document.body.append(element);
    element.style.top = `${y - element.clientHeight / 2}px`;
    element.style.left = `${x - element.clientWidth / 2}px`;
    return element;
  }

  function skip(except) {
    skipped = true;
    settle(pagePart);
    rowParts.forEach((part) => settle(part));
    // Shows every row and letter the intro has not reached yet.
    root.classList.add("x29a-skipped");
    Array.from(pendingSleeps).forEach((wake) => wake());
    document.getAnimations().forEach((animation) => {
      if (except.has(animation)) return;
      try {
        animation.finish();
      } catch {
        // Infinite animations cannot finish; leave them running.
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    // The box opens from a line to its full height (x29a-lineglow in
    // 0x29a.css). It is still collapsed here, so measure what it holds; the
    // borders count too, since its max-height is a border-box height.
    // Kode Mono may still be loading; measure again once it has.
    const box = document.querySelector(".pf-v5-c-login__main");
    const measureBox = () => {
      const borders = box.offsetHeight - box.clientHeight;
      box.style.setProperty("--x29a-box-height", `${box.scrollHeight + borders}px`);
    };
    if (box) {
      measureBox();
      document.fonts?.ready.then(measureBox);
    }

    if (reducedMotion) return;

    // Listens on window in the capture phase, so it sees every click before
    // the page and Keycloak's own handlers do.
    window.addEventListener(
      "click",
      (event) => {
        // Every click skips the intro, but only one on the background ripples.
        // Keyboard "clicks" carry no position (detail 0), so they never ripple
        // and always go through: whoever tabbed to a button meant to press it.
        const pointer = event.detail > 0;
        const keep = new Set();
        if (pointer && event.target.matches?.(BACKGROUND_SELECTOR)) {
          ripple(event.clientX, event.clientY).getAnimations().forEach((a) => keep.add(a));
        }
        // A button, link or checkbox that is still invisible, fading in, half
        // typed or moving, or that only just appeared, was not what the click
        // was aimed at: it was meant to skip, not to sign in or leave the
        // page. A row that has been shown for a while takes clicks even while
        // later rows are still being typed.
        if (pointer) {
          const row = event.target.closest?.(".x29a-row");
          const part = (row && rowParts.get(row)) || pagePart;
          const now = performance.now();
          if (now < part.settledAt + CLICK_GRACE || now < part.quietUntil) {
            part.quietUntil = now + CLICK_GRACE;
            event.preventDefault();
            event.stopImmediatePropagation();
          }
        }
        queueMicrotask(() => skip(keep));
      },
      { capture: true },
    );
    // The username field has focus from the start; whoever types into it
    // before the box has opened should see the whole form at once.
    document.addEventListener("keydown", () => skip(new Set()), { once: true });

    const heading = prepare(document.getElementById("kc-header-wrapper"));
    if (heading) type(heading);
    if (!box) {
      // Nothing moves: the heading is typed in place and takes no clicks.
      settle(pagePart, -Infinity);
      return;
    }

    // The "./" in front is typed with the title; 0x29a.css drops its own.
    const title = prepare(document.getElementById("kc-page-title"), "./");
    const rows = rowsOf(box).map((row) => {
      row.classList.add("x29a-row");
      rowParts.set(row, newPart());
      return { row, texts: textsOf(row) };
    });

    async function intro() {
      settle(pagePart);
      if (title) await type(title);
      for (const { row, texts } of rows) {
        row.classList.add("x29a-revealed");
        // A row is shown once it has faded in and all its texts are typed.
        const shown = [
          ...texts.map((letters) => type(letters)),
          ...row.getAnimations().map((animation) => animation.finished),
        ];
        Promise.allSettled(shown).then(() => settle(rowParts.get(row)));
        await sleep(ROW_STAGGER);
      }
    }

    const opening = box.getAnimations().find((a) => a.animationName === "x29a-lineglow");
    if (opening) opening.finished.then(intro, intro);
    else intro();
  });
})();
