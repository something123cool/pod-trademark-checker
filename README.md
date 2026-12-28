# POD Trademark Checker

[![CI](https://github.com/something123cool/pod-trademark-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/something123cool/pod-trademark-checker/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/something123cool/pod-trademark-checker)](https://github.com/something123cool/pod-trademark-checker/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)

Free pre-listing trademark screening for print-on-demand sellers
(Etsy, Printify, Amazon Merch, …). Type your design phrase, get back:

- a **risk level** — No obvious hit / Low / Medium / High
- the **matching live US trademarks** (owner, classes, serial/registration numbers)
- **plain-language advice** on what to do next

## What it looks like

Real screenshots of the web UI (same page the EXE opens):

**1. Enter your design phrase, pick the product, click Check**

![Home page with phrase input](docs/screenshot-home.png)

**2. High-risk result** — `Just Do It Like Nike` on a T-shirt:
risk level **High**, the brand hits, matching live USPTO marks with
owners/classes/serial numbers, and the advice "Do not list it."

![High-risk result for Just Do It Like Nike](docs/screenshot-high-risk.png)

**3. No-obvious-hit result** — `Coffee And Plants Make Me Happy`:
no obvious conflict in the built-in list or USPTO federal records,
related records still shown for a manual re-check before listing.

![No-obvious-hit result](docs/screenshot-no-obvious-hit.png)

## Install

### Windows — download the EXE (no Python needed)

1. Go to [Releases](https://github.com/something123cool/pod-trademark-checker/releases)
   and download `pod-trademark-checker.exe`.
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
Not yet — text only in v0.1.0. Copycat and image-theft monitoring is on the
roadmap below.

**Is my phrase sent anywhere?**
Only the queried terms go to the USPTO search endpoint (same as searching
tmsearch.uspto.gov yourself). Everything else runs locally; `--offline`
sends nothing at all.

**Why is it free?**
The checker is MIT-licensed and free forever. If it saves your shop once,
star the repo and tell another seller.

## Hosted full version

This repo is the free, open-source **single-phrase checker** (v0.1.0).
The hosted full version adds, for sellers who need whole-shop coverage:

- **full Etsy listing check** — title + 13 tags + description judged field
  by field, safer title rewrite, ≤20-char tag replacements, Etsy
  AI-disclosure policy check, EU/UK register links
- whole-shop **batch screening** (paste phrases or upload a CSV, ranked report)
- **daily monitoring** against newly registered USPTO marks, with alerts
- **artwork image check** (reads the words printed in your design)
- **takedown appeal letter** generator
- **shop-name check** (trademark risk + domain / handle availability)
- searchable product picker (740+ products across all 45 USPTO classes)

Free tier covers single checks, listing checks, image check, appeal letters
and name checks. One-time whole-shop **audit** (no subscription): $9.99 for
25 listings / $29 for 100. Pro ($19/mo) adds 100-phrase batches and
whole-shop monitoring with email alerts; Ultra ($49/mo) covers up to 5 shops. The hosted version is a separate
closed-source service — this repo stays MIT and free.

## Roadmap

- [x] Listing copy audit — title + 13 tags + description (hosted version)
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
返回风险等级、命中的美国联邦商标和处理建议。Windows 用户去 Releases 下载
exe 双击即可（不用装 Python）；也可以 `python3 check.py` 跑网页版或命令行。
只查文字、只查美国联邦记录，是初筛、不是律师意见、不保证不侵权。
后续规划：批量检查、listing 文案审计、盗图监控、欧盟商标查询。
