(() => {
  const picker = document.querySelector(".time-picker");
  if (typeof picker.showModal !== "function") return;

  const input = document.querySelector('input[name="interview_time"]');
  const trigger = input.nextElementSibling;
  const form = picker.querySelector("form");
  const hour = form.elements.hour;
  const minute = form.elements.minute;
  const period = form.elements.period;
  const preview = form.querySelector("output");

  function updateTrigger() {
    const [hours, minutes] = input.value.split(":");
    const label = input.value
      ? `${Number(hours) % 12 || 12}:${minutes} ${Number(hours) >= 12 ? "PM" : "AM"}`
      : "Select time";
    trigger.querySelector(".date-trigger-label").textContent = label;
    trigger.setAttribute("aria-label", "Interview time: " + label);
  }

  function updatePreview() {
    preview.textContent = `${hour.value}:${minute.value} ${period.value}`;
  }

  trigger.addEventListener("click", () => {
    const [hours, minutes] = (input.value || "09:00").split(":");
    hour.value = String(Number(hours) % 12 || 12);
    minute.value = minutes;
    period.value = Number(hours) >= 12 ? "PM" : "AM";
    updatePreview();
    picker.returnValue = "";
    picker.showModal();
  });

  form.addEventListener("change", updatePreview);
  picker.addEventListener("close", () => {
    if (picker.returnValue === "save") {
      const hours = (Number(hour.value) % 12) + (period.value === "PM" ? 12 : 0);
      input.value = String(hours).padStart(2, "0") + ":" + minute.value;
    } else if (picker.returnValue === "clear") {
      input.value = "";
    }
    updateTrigger();
    trigger.focus();
  });

  updateTrigger();
  input.hidden = true;
  trigger.hidden = false;
})();
