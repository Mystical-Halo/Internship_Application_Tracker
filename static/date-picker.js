const calendar = document.querySelector(".date-picker");
const title = calendar.querySelector("h2");
const days = calendar.querySelector(".calendar-days");
const monthLabel = new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" });
const dateLabel = new Intl.DateTimeFormat("en-US", { dateStyle: "long" });
const today = new Date();
let input;
let trigger;
let month;

function dateValue(date) {
  const pad = number => String(number).padStart(2, "0");
  return [String(date.getFullYear()).padStart(4, "0"), pad(date.getMonth() + 1),
    pad(date.getDate())].join("-");
}

function updateTrigger(field, button) {
  const value = field.value;
  const label = button.dataset.dateLabel;
  const display = value ? dateLabel.format(new Date(value + "T12:00:00"))
    : button.dataset.datePrompt || "Enter " + label.toLowerCase();
  button.querySelector(".date-trigger-label").textContent = display;
  button.setAttribute("aria-label", label + ": " + display);
}

const statusSelect = document.querySelector(".editor select[name=status]");
const statusFields = document.querySelectorAll(".editor [data-status-for]");

function updateStatusFields() {
  for (const field of statusFields) {
    const active = field.dataset.statusFor === statusSelect.value;
    field.hidden = !active;
    for (const value of field.querySelectorAll("input")) {
      value.disabled = !active;
      value.required = active;
    }
  }
}

statusSelect.addEventListener("change", updateStatusFields);
updateStatusFields();

function selectDate(value) {
  input.value = value;
  updateTrigger(input, trigger);
  calendar.close();
}

function renderMonth() {
  title.textContent = monthLabel.format(month);
  days.replaceChildren();

  for (let index = 0; index < month.getDay(); index++) {
    days.append(document.createElement("span"));
  }

  for (const date = new Date(month); date.getMonth() === month.getMonth(); date.setDate(date.getDate() + 1)) {
    const value = dateValue(date);
    const day = document.createElement("button");
    day.type = "button";
    day.textContent = date.getDate();
    day.setAttribute("aria-label", dateLabel.format(date));
    day.setAttribute("aria-pressed", String(value === input.value));
    if (value === dateValue(today)) day.setAttribute("aria-current", "date");
    day.addEventListener("click", () => selectDate(value));
    days.append(day);
  }
}

if (typeof calendar.showModal === "function") {
  for (const field of document.querySelectorAll('.editor input[type="date"]')) {
    const button = field.nextElementSibling;
    updateTrigger(field, button);
    field.hidden = true;
    button.hidden = false;
    button.addEventListener("click", () => {
      input = field;
      trigger = button;
      month = field.value ? new Date(field.value + "T12:00:00") : new Date(today);
      month.setDate(1);
      renderMonth();
      calendar.showModal();
      (days.querySelector('[aria-pressed="true"]') || days.querySelector('[aria-current="date"]') ||
        days.querySelector("button")).focus();
    });
  }

  for (const navigation of calendar.querySelectorAll("[data-month]")) {
    navigation.addEventListener("click", () => {
      const next = new Date(month);
      next.setMonth(next.getMonth() + Number(navigation.dataset.month));
      if (next.getFullYear() >= 1 && next.getFullYear() <= 9999) {
        month = next;
        renderMonth();
      }
    });
  }

  calendar.querySelector("[data-clear]").addEventListener("click", () => selectDate(""));
  calendar.querySelector("[data-close]").addEventListener("click", () => calendar.close());
  calendar.addEventListener("close", () => trigger.focus());
}
