// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: green; icon-glyph: wallet;

/**
 * Finma At-a-Glance iOS Widget for Scriptable.
 * Displays Net Worth, PostFinance Cash, Findependent Portfolio, and Month Spend vs Budget.
 */

const API_URL = "https://finma.internal/api/v1/summary";
const API_TOKEN = "YOUR_API_TOKEN_HERE";

async function fetchSummary() {
  const req = new Request(API_URL);
  req.headers = {
    "Authorization": `Bearer ${API_TOKEN}`,
    "Accept": "application/json"
  };
  req.timeoutInterval = 8;
  try {
    return await req.loadJSON();
  } catch (err) {
    return null;
  }
}

async function createWidget() {
  const data = await fetchSummary();
  const widget = new ListWidget();
  widget.backgroundColor = new Color("#1c1c1e");
  widget.setPadding(14, 14, 14, 14);

  if (!data) {
    const errTitle = widget.addText("Finma");
    errTitle.textColor = Color.white();
    errTitle.font = Font.boldSystemFont(14);
    widget.addSpacer(4);
    const errText = widget.addText("Connect to Tailscale VPN");
    errText.textColor = Color.gray();
    errText.font = Font.systemFont(11);
    return widget;
  }

  // Header: Net Worth
  const title = widget.addText("NET WORTH");
  title.textColor = new Color("#8e8e93");
  title.font = Font.semiboldSystemFont(10);
  widget.addSpacer(2);

  const netWorth = widget.addText(`CHF ${data.net_worth.toLocaleString("de-CH", { minimumFractionDigits: 2 })}`);
  netWorth.textColor = Color.white();
  netWorth.font = Font.boldSystemFont(18);
  widget.addSpacer(8);

  // Accounts Row
  const row = widget.addStack();
  row.layoutHorizontally();

  // PostFinance Column
  const pfStack = row.addStack();
  pfStack.layoutVertically();
  const pfLabel = pfStack.addText("PostFinance");
  pfLabel.textColor = new Color("#8e8e93");
  pfLabel.font = Font.systemFont(10);
  const pfVal = pfStack.addText(`CHF ${Math.round(data.postfinance_cash).toLocaleString("de-CH")}`);
  pfVal.textColor = new Color("#30d158");
  pfVal.font = Font.mediumSystemFont(13);

  row.addSpacer(14);

  // Findependent Column
  const findStack = row.addStack();
  findStack.layoutVertically();
  const findLabel = findStack.addText("Findependent");
  findLabel.textColor = new Color("#8e8e93");
  findLabel.font = Font.systemFont(10);
  const findVal = findStack.addText(`CHF ${Math.round(data.findependent_portfolio).toLocaleString("de-CH")}`);
  findVal.textColor = new Color("#0a84ff");
  findVal.font = Font.mediumSystemFont(13);

  widget.addSpacer(8);

  // Month Spend vs Budget
  const spendText = widget.addText(`Spend: CHF ${Math.round(data.month_spend).toLocaleString("de-CH")} / ${Math.round(data.month_budget).toLocaleString("de-CH")}`);
  spendText.textColor = new Color("#ff9f0a");
  spendText.font = Font.systemFont(11);

  return widget;
}

const widget = await createWidget();
if (config.runsInWidget) {
  Script.setWidget(widget);
} else {
  widget.presentMedium();
}
Script.complete();
