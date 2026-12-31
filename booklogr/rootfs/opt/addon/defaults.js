// Where BookLogr starts in Home Assistant, on each device. You can change these in its settings.
const defaults = {
  library_visible_tabs: JSON.stringify({ all: true, currentlyReading: true, completed: true, toBeRead: true, didNotFinish: true }),
  library_default_view: "All",
  "flowbite-theme-mode": matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light",
  show_welcome_screen: "false",
};
for (const [key, value] of Object.entries(defaults)) {
  if (localStorage.getItem(key) === null) localStorage.setItem(key, value);
}
