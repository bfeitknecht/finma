// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: green; icon-glyph: wallet;

// finma widget for Scriptable: net worth, the largest balances, month spend.
// The token lives in the iOS Keychain, not in this file. Set it once: run the
// script in the app, it asks for the token.

const API_URL = "https://finma.internal/api/v1/summary";
const KEY = "finma-api-token";

if (!Keychain.contains(KEY)) {
  const alert = new Alert();
  alert.title = "finma API token";
  alert.addSecureTextField("token");
  alert.addAction("Save");
  await alert.present();
  Keychain.set(KEY, alert.textFieldValue(0));
}

const chf = (n) => Math.round(n).toLocaleString("de-CH");
const grey = new Color("#8e8e93");

async function fetchSummary() {
  const req = new Request(API_URL);
  req.headers = { Authorization: `Bearer ${Keychain.get(KEY)}` };
  req.timeoutInterval = 8;
  try {
    const data = await req.loadJSON();
    return req.response.statusCode === 200 ? data : null;
  } catch {
    return null;
  }
}

function text(stack, value, font, color) {
  const t = stack.addText(value);
  t.font = font;
  t.textColor = color;
  t.lineLimit = 1;
  return t;
}

async function createWidget() {
  const data = await fetchSummary();
  const widget = new ListWidget();
  widget.backgroundColor = new Color("#1c1c1e");
  widget.setPadding(14, 14, 14, 14);

  if (!data) {
    text(widget, "finma", Font.boldSystemFont(14), Color.white());
    widget.addSpacer(4);
    text(
      widget,
      "No data. Tailscale on? Token right?",
      Font.systemFont(11),
      grey,
    );
    return widget;
  }

  text(widget, "NET WORTH", Font.semiboldSystemFont(10), grey);
  text(
    widget,
    `${data.currency} ${chf(data.net_worth)}`,
    Font.boldSystemFont(18),
    Color.white(),
  );
  widget.addSpacer(8);

  // The three largest balances, by institution ("Assets:CH:PostFinance" -> "PostFinance").
  const row = widget.addStack();
  const top = Object.entries(data.balances)
    .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
    .slice(0, 3);
  for (const [account, value] of top) {
    const col = row.addStack();
    col.layoutVertically();
    text(col, account.split(":").pop(), Font.systemFont(10), grey);
    text(
      col,
      chf(value),
      Font.mediumSystemFont(13),
      value < 0 ? Color.red() : new Color("#30d158"),
    );
    row.addSpacer(12);
  }

  widget.addSpacer(8);
  const warn = data.errors ? `  ${data.errors} ledger errors` : "";
  text(
    widget,
    `Spend this month: ${chf(data.month_spend)}${warn}`,
    Font.systemFont(11),
    new Color("#ff9f0a"),
  );
  return widget;
}

const widget = await createWidget();
if (config.runsInWidget) {
  Script.setWidget(widget);
} else {
  await widget.presentMedium();
}
Script.complete();
