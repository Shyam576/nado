// dashboard/static/life.js — Money page: read-only budget and price widgets.
// No write paths anywhere on this page — expenses are owned by chat input
// already; this page only visualizes.

async function api(path) {
  const res = await fetch(path);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

function showError(message) {
  const banner = document.getElementById("error-banner");
  banner.textContent = message;
  banner.style.display = "block";
  setTimeout(() => (banner.style.display = "none"), 5000);
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

// --- Money ---------------------------------------------------------------

async function loadMoney() {
  try {
    const money = await api("/api/money");
    renderMoneyTiles(money);
    if (money.budget !== null) {
      renderMeter(document.getElementById("budget-meter"), money.pct_used, {
        label: `${money.month_total.toLocaleString()} / ${money.budget.toLocaleString()} BTN (${Math.round(money.pct_used)}%)`,
      });
    } else {
      document.getElementById("budget-meter").innerHTML = '<p class="empty">No budget set.</p>';
    }
    renderBarChart(
      document.getElementById("spend-chart"),
      money.by_category.map((c) => ({ label: c.category, value: c.total })),
      { unit: "" }
    );
  } catch (err) {
    showError(err.message);
  }
}

function renderMoneyTiles(money) {
  const tiles = [];
  tiles.push(tile("This cycle", `${money.month_total.toLocaleString()} BTN`));
  if (money.gold) {
    tiles.push(tile("Gold (USD/oz)", `$${money.gold.price.toLocaleString()}`, money.gold.change_24h_pct));
  }
  if (money.ter && money.ter.btn) {
    tiles.push(tile("TER/BTN", money.ter.btn.ask.toFixed(2), money.ter.btn.change_24h_pct));
  }
  document.getElementById("money-tiles").innerHTML = tiles.join("");
}

function tile(label, value, deltaPct) {
  let delta = "";
  if (deltaPct !== undefined && deltaPct !== null) {
    const dir = deltaPct >= 0 ? "up" : "down";
    const arrow = deltaPct >= 0 ? "▲" : "▼";
    delta = `<div class="stat-delta ${dir}">${arrow} ${Math.abs(deltaPct).toFixed(1)}% (24h)</div>`;
  }
  return `<div class="stat-tile"><div class="stat-label">${escapeHtml(label)}</div><div class="stat-value">${escapeHtml(value)}</div>${delta}</div>`;
}

document.addEventListener("DOMContentLoaded", () => {
  loadMoney();
});
