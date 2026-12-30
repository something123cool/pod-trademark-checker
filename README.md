# POD Trademark Checker

[![CI](https://github.com/something123cool/pod-trademark-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/something123cool/pod-trademark-checker/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/something123cool/pod-trademark-checker)](https://github.com/something123cool/pod-trademark-checker/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)

Free pre-listing trademark screening for print-on-demand sellers
(Etsy, Printify, Amazon Merch, …).

**Live site: [SloganGuard — sloganguard.com](https://sloganguard.com)**
(hosted full version, currently v0.7.1) — 3 free single checks a day
with no sign-up, free account for unlimited single checks, full Etsy listing
checks, batch audit, artwork image text (OCR) check, CSV watchlist daily
monitoring with email alerts (import a shop export — no shop login),
takedown appeal letters and shop-name checks. Pro ($19/month) and Ultra
($49/month — 500-phrase batches, 2,500-phrase monitoring, 5 team seats
with shared watchlists and alert routing, check-log CSV export, priority
support) checkout are open via Creem; one-time Audit 25/100 packs are
still on a waitlist. Example phrases on the home page don't use up a
free check. This repo is the free open-source
single-phrase checker (v0.1.0) plus the Windows EXE below.

Type your design phrase, get back:

- a **risk level** — No obvious hit / Low / Medium / High
- the **matching live US trademarks** (owner, classes, serial/registration numbers)
- **plain-language advice** on what to do next

## What it looks like

Real screenshots — first the hosted full version, then results from
this open-source checker (the page the EXE opens):

**1. Hosted full version — [sloganguard.com](https://sloganguard.com)
(v0.7.1)**: screen a phrase free, or audit the whole shop.

![SloganGuard home page, hosted v0.7.1](docs/screenshot-home.png)

**2. High-risk result** (open-source checker) — `Just Do It Like Nike` on a T-shirt:
risk level **High**, the brand hits, matching live USPTO marks with
owners/classes/serial numbers, and the advice "Do not list it."

![High-risk result for Just Do It Like Nike](docs/screenshot-high-risk.png)

**3. No-obvious-hit result** (open-source checker) — `Coffee And Plants Make Me Happy`:
no obvious conflict in the built-in list or USPTO federal records,
related records still shown for a manual re-check before listing.

![No-obvious-hit result](docs/screenshot-no-obvious-hit.png)

## Install

### Windows — download the EXE (no Python needed)

1. Download the EXE directly:
   [pod-trademark-checker.exe (v0.1.0)](https://github.com/something123cool/pod-trademark-checker/releases/download/v0.1.0/pod-trademark-checker.exe)
   — or browse all [Releases](https://github.com/something123cool/pod-trademark-checker/releases).
2. Double-click it. Your browser opens the checker page automatically.
3. Keep the black console window open while you use it; close it to quit.

Windows may show a SmartScreen warning because the EXE is not code-signed:
"More info" → "Run anyway" if you trust this repo, or run from source below.

### From source (any OS, Python 3.9+, zero dependencies)

```bash
git clone https://github.com/something123cool/pod-trademark-checker.git
cd pod-trademark-checker
python3 check.py        # web UI at http://127.0.0.1:8765
```

## Usage

Web UI: enter the phrase, pick the product, click **Check**.

Command line:

```bash
python3 check.py "Just Do It Like Nike"
python3 check.py --product mug "Disney Princess Birthday Girl"
python3 check.py --class 25,35 --json "your phrase here"
python3 check.py --offline "your phrase"   # built-in list only, no network
```

Products map to Nice classes: tshirt=25, mug=21, sticker/poster=16,
tote=18, phone case=9. Use `--class` to assess any other classes directly.

## How it works

1. **Built-in brand list** — 76 well-known brands / characters / slogans POD
   sellers most often trip over, matched exactly, contained (`justdoitfan`)
   and by look-alike spelling (`nikee`).
2. **Live USPTO lookup** — queries the USPTO trademark search backend
   (tmsearch.uspto.gov) for live federal marks, scored by name similarity and
   class relevance (same class / neighboring class / other class).
   Results are cached locally for 7 days; if the endpoint is unreachable the
   tool falls back to the built-in list and tells you.

## Limits — read this

- **Preliminary knockout screening only. Not legal advice, and no guarantee
  of non-infringement.** "No obvious hit" does not mean "safe to sell".
- **Text only** — logos, artwork, character likeness and trade dress are
  not checked.
- **US federal records only** — state marks, common-law (unregistered)
  marks and other countries are not covered. Celebrity names, movie/TV
  titles and song lyrics can still get a listing taken down.
- The USPTO endpoint is the public web-search backend, not an official
  documented API; it may change or rate-limit.
- For a design you plan to sell at volume, re-check the full slogan manually
  at [tmsearch.uspto.gov](https://tmsearch.uspto.gov) and consider a
  trademark attorney.

## FAQ

**My listing was taken down and the platform won't say which word. Can this help?**
Yes — run your title, tags and design phrase through it. The hits list shows
which words match live marks in your product class, which is usually where
the complaint came from. Check backend keywords too, not just the artwork.

**A common word like "princess" or "coffee" got flagged. Is my design dead?**
Not necessarily. Common words registered on their own are scored lower:
using them inside a slogan is usually lower risk, but making the word itself
the main visual or brand name is where sellers get hurt. The advice line
explains which case you are in.

**Does it check images / stolen artwork?**
The open-source checker is text only. The hosted version at
[sloganguard.com](https://sloganguard.com) reads the words printed in your
artwork (OCR) and screens them, with the OCR text editable for re-checking.
Wordless characters, logo shapes and stolen-artwork detection are not
covered anywhere yet.

**Is my phrase sent anywhere?**
Only the queried terms go to the USPTO search endpoint (same as searching
tmsearch.uspto.gov yourself). Everything else runs locally; `--offline`
sends nothing at all.

**Why is it free?**
The checker is MIT-licensed and free forever. If it saves your shop once,
star the repo and tell another seller.

## Hosted full version

This repo is the free, open-source **single-phrase checker** (v0.1.0).
The hosted full version — **[SloganGuard](https://sloganguard.com)**,
currently v0.7.1 — adds, for sellers who need whole-shop coverage:

- **full Etsy listing check** — title + 13 tags + description judged field
  by field, safer title rewrite, ≤20-char tag replacements, Etsy
  AI-disclosure policy check, EU/UK/Canada register links
- **judgment engine, not just exact spelling** — look-alike and sound-alike
  variants, word-order swaps, spacing/digit variants, class relevance and
  trademark-status weighting over a 4,000+ mark watchlist (including POD
  trap words like Onesie / Velcro / Tiffany Blue), every hit with its reason
- whole-shop **batch screening** — paste phrases or upload a CSV (Etsy-style
  exports and header rows handled), ranked report, CSV + printable PDF
- **daily monitoring** — free account with verified email; import a shop
  CSV export (title + tags columns) or paste phrases; saved phrases are
  re-checked daily against the latest USPTO data, risk changes are emailed
  from hello@sloganguard.com; lists merge per product, phrases removable
  one by one
- **artwork image check** — OCR reads the words printed in your design
  (editable, one-click re-check); wordless art is honestly out of scope
- **takedown appeal letter** generator and **shop-name check**
  (trademark risk + domain / handle availability)
- searchable product picker (740+ products across all 45 USPTO classes),
  real enforcement **cases**, accounts with check history, and legal pages
  (terms / privacy / refund / disclaimer / contact)

Free tier covers single checks, listing checks, image check, appeal letters,
name checks, 10-phrase batches and 10 monitored phrases. **Pro ($19/mo,
checkout open via Creem)** adds 100-phrase batches, PDF reports and
CSV watchlist monitoring (title + tags imported from a shop export, up to 500 phrases) with email alerts. **Ultra ($49/mo,
checkout open)** is for multi-shop operators and small teams: 500-phrase
batches, 2,500 monitored phrases, 5 seats sharing one watchlist with
risk-change alerts routed to every seat, check-log CSV export, and
priority support with catalog-migration onboarding. One-time whole-shop
**audits** ($9.99 / 25 listings, $29 / 100) are still on a waitlist
(not on sale yet). Product updates are posted at
[sloganguard.com/updates](https://sloganguard.com/updates). The hosted version is a separate closed-source service — this
repo stays MIT and free.

## Roadmap

- [x] Listing copy audit — title + 13 tags + description (hosted version)
- [x] Batch audit, image OCR check, appeal letters, shop-name check (hosted)
- [x] Daily monitoring with email alerts + Pro checkout (hosted)
- [ ] Copycat / image-theft monitoring for your own bestsellers
- [ ] EUIPO (EU) live lookup — API client ready, access approval pending; UK IPO has no public API (official links in hosted version)

Ideas and false-positive reports welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## Development

```bash
python3 -m unittest discover -s tests -v   # offline unit tests
```

Standard library only, by design. Releases are tagged `vX.Y.Z`; GitHub
Actions builds the Windows EXE and publishes it with notes from
[CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE) — free to use, modify and redistribute.

---

中文说明：给 POD/Etsy 卖家上架前做商标初筛的免费开源工具。输入设计文案，
返回风险等级、命中的美国联邦商标和处理建议。Windows 用户直接下载
[EXE](https://github.com/something123cool/pod-trademark-checker/releases/download/v0.1.0/pod-trademark-checker.exe)
双击即可（不用装 Python）；也可以 `python3 check.py` 跑网页版或命令行。
完整版在 [sloganguard.com](https://sloganguard.com)：整店批量审计、listing
文案审计、图片文字 OCR 检查、每日监控邮件告警、申诉信、店名检查，Pro
$19/月、Ultra $49/月（500 批量、2,500 监控、5 席位共享）已开放收款。
只查文字（图片只读图中文字）、以美国联邦记录为主，
是初筛、不是律师意见、不保证不侵权。
