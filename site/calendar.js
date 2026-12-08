"use strict";

function calendarDate(year, month, day) {
  const date = new Date(0);
  date.setUTCFullYear(year, month, day);
  return date;
}

function initDateCalendar(control, dateYears, onChange) {
  const input = control.querySelector("input");
  const error = document.getElementById(input.getAttribute("aria-describedby"));
  const trigger = control.querySelector(".date-trigger");
  const panel = control.querySelector(".date-calendar");
  panel.append(document.getElementById("date-calendar-template").content.cloneNode(true));
  const yearSelect = panel.querySelector(".calendar-year");
  const monthLabel = panel.querySelector(".calendar-month-label");
  const prev = panel.querySelector(".calendar-prev");
  const next = panel.querySelector(".calendar-next");
  const days = panel.querySelector(".calendar-days");
  const activeDay = () => days.querySelector('[tabindex="0"]');
  let activeDate, today, displayedYears, value = "";

  function showError(message) {
    input.setCustomValidity(message);
    if (message) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
    error.textContent = message;
  }

  function commit() {
    const text = input.value.trim().replaceAll("/", "-");
    if (text) {
      const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
      if (!parts || Number(parts[1]) === 0 || calendarDate(+parts[1], +parts[2] - 1, +parts[3]).toISOString().slice(0, 10) !== text) {
        showError("请输入有效日期（YYYY-MM-DD）");
        return;
      }
    }
    showError("");
    input.value = text;
    if (text === value) return;
    value = text;
    onChange();
  }

  function render() {
    const year = activeDate.getUTCFullYear(), month = activeDate.getUTCMonth();
    const selectedYear = Number(value.slice(0, 4));
    const years = [...new Set([...dateYears, today.getUTCFullYear(), selectedYear || year, year])].sort((a, b) => b - a);
    if (years.join() !== displayedYears) {
      yearSelect.replaceChildren(...years.map((y) => new Option(`${y}年`, y)));
      displayedYears = years.join();
    }
    yearSelect.value = year;
    monthLabel.textContent = `${month + 1}月`;
    prev.disabled = year === 1 && month === 0;
    next.disabled = year === 9999 && month === 11;

    const first = calendarDate(year, month, 1);
    const last = calendarDate(year, month + 1, 0).getUTCDate();
    const buttons = [];
    for (let day = 1; day <= last; day++) {
      const date = calendarDate(year, month, day);
      const iso = date.toISOString().slice(0, 10);
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.date = iso;
      button.textContent = day;
      button.tabIndex = day === activeDate.getUTCDate() ? 0 : -1;
      button.setAttribute("aria-label", `${year}年${month + 1}月${day}日`);
      button.setAttribute("aria-pressed", String(iso === value));
      if (+date === +today) button.setAttribute("aria-current", "date");
      if (day === 1) button.style.gridColumnStart = first.getUTCDay() + 1;
      buttons.push(button);
    }
    days.replaceChildren(...buttons);
  }

  function position() {
    const overflow = control.getBoundingClientRect().left + panel.offsetWidth + 8 - document.documentElement.clientWidth;
    panel.style.left = `${-Math.max(0, overflow)}px`;
  }

  function close(restoreFocus = false) {
    panel.hidden = true;
    trigger.setAttribute("aria-expanded", "false");
    if (restoreFocus) trigger.focus();
  }

  function browse(year, month) {
    const last = calendarDate(year, month + 1, 0).getUTCDate();
    const date = calendarDate(year, month, Math.min(activeDate.getUTCDate(), last));
    if (date.getUTCFullYear() < 1 || date.getUTCFullYear() > 9999) return;
    activeDate = date;
    render();
  }

  function open() {
    commit();
    const now = new Date();
    today = calendarDate(now.getFullYear(), now.getMonth(), now.getDate());
    activeDate = value ? new Date(`${value}T00:00:00Z`) : today;
    render();
    panel.hidden = false;
    trigger.setAttribute("aria-expanded", "true");
    position();
    yearSelect.focus();
  }

  trigger.addEventListener("click", () => {
    if (panel.hidden) open();
    else close(true);
  });
  input.addEventListener("change", commit);
  input.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "Enter") {
      event.preventDefault();
      commit();
    } else if (event.key === "Tab" && !event.shiftKey && !event.altKey && !event.ctrlKey && !event.metaKey) {
      // Safari's default Tab policy can skip the calendar button.
      event.preventDefault();
      trigger.focus();
    }
  });

  yearSelect.addEventListener("change", () => browse(Number(yearSelect.value), activeDate.getUTCMonth()));
  prev.addEventListener("click", () => browse(activeDate.getUTCFullYear(), activeDate.getUTCMonth() - 1));
  next.addEventListener("click", () => browse(activeDate.getUTCFullYear(), activeDate.getUTCMonth() + 1));
  days.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    input.value = button.dataset.date;
    commit();
    close(true);
  });
  days.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[event.key];
    if (!step) return;
    event.preventDefault();
    const date = calendarDate(activeDate.getUTCFullYear(), activeDate.getUTCMonth(), activeDate.getUTCDate() + step);
    if (date.getUTCFullYear() < 1 || date.getUTCFullYear() > 9999) return;
    activeDate = date;
    render();
    activeDay().focus();
  });
  control.addEventListener("keydown", (event) => {
    if (panel.hidden) return;
    if (event.key === "Escape") {
      event.preventDefault();
      close(true);
    } else if (event.key === "Tab" && panel.contains(event.target)) {
      // Safari's default Tab policy can skip the calendar buttons.
      const stops = [yearSelect, prev, next, activeDay()].filter((element) => !element.disabled);
      const index = stops.indexOf(event.target);
      if (index === -1) return;
      const target = stops[index + (event.shiftKey ? -1 : 1)];
      if (target || event.shiftKey) {
        event.preventDefault();
        if (target) target.focus();
        else close(true);
      }
    }
  });
  for (const eventName of ["pointerdown", "focusin"]) {
    document.addEventListener(eventName, (event) => {
      if (!panel.hidden && !panel.contains(event.target) && event.target !== trigger && !trigger.contains(event.target)) close();
    });
  }
  window.addEventListener("resize", () => { if (!panel.hidden) position(); });
  return {
    get value() { return value; },
    reset() {
      input.value = value = "";
      showError("");
      close();
    },
  };
}
