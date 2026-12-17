# Spanish Price Board

Trade prices for Spanish olive oil, olives, pigs, ibérico meats, manchego milk and almonds, shown like a stock exchange: a moving ticker, price changes, charts and 12-month highs and lows. It also has UK shop prices and an import cost calculator. Built in the same style as The Ops Hub.

## Where the prices come from

| Prices | Source | How they update |
|---|---|---|
| Olive oil | European Commission agri-food data portal, Spain's average national price | Automatically, every morning |
| Table olives | Junta de Andalucía, Observatorio de Precios y Mercados | Automatically, in season (about September to November) |
| White pigs | European Commission agri-food data portal, class S carcase price | Automatically, every morning |
| Ibérico pigs and cuts | Lonja Agropecuaria de Salamanca | By hand, in `data/exchanges.csv` |
| Manchego milk and almonds | Lonja de Albacete | By hand, in `data/exchanges.csv` |
| White pork legs | Mercolleida | By hand, in `data/exchanges.csv` |
| UK shop prices | Tesco, Ocado, Waitrose and Brindisa websites | By hand, in `data/retail.csv` |
| Import duty and border charges | UK tariff and GOV.UK | By hand, in the Import costs section of `index.html` |
| Euro to pound rate | European Central Bank | Automatically |

These are bulk and raw-material prices. The sources don't quote finished cured hams, chorizo or bottled estate oils.

## Adding new exchange prices

1. Open `data/exchanges.csv` and choose the pencil icon to edit it.
2. Add one line per product at the bottom: `date,id,low,high`, for example `2026-12-21,jcc,7.70,8.20`. The ids are listed in `data/products.json`.
3. Leave out anything the exchange marks "S. / C." (no quote).
4. Commit the change. The board rebuilds itself within a minute or two.

## What's in this repository

| Path | What it is |
|---|---|
| `index.html` | The whole board: one page, no build step |
| `data/prices.json` | Every price the page shows. Generated, so don't edit it |
| `data/products.json` | The list of products |
| `data/exchanges.csv` | Exchange prices, kept by hand |
| `data/retail.csv` | UK shop prices, kept by hand |
| `scripts/update.py` | Collects the prices |
| `.github/workflows/update-prices.yml` | Runs the collection every morning |
| `fonts/` | Inter, with its licence |

## Putting it online

In the repository's **Settings**, open **Pages**, choose **Deploy from a branch**, then `main` and `/ (root)`. On a free GitHub account the repository has to be public for this.

## Disclaimer

Import costs are a guide, not customs advice. Duty rates and border charges were looked up on 17 December 2026.

Market prices are a guide to direction, not an offer to buy or sell. Check the original source before relying on a figure.
