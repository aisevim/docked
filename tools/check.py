"""Vérification automatique de Docked, en français et en anglais.

Pour chaque langue, le script ouvre index.html dans un navigateur sans fenêtre et :
  - parcourt les 45 leçons ;
  - clique sur chaque élément des schémas et vérifie qu'il a une fiche ;
  - vérifie que chaque leçon a des sources et des liens vers la doc officielle ;
  - signale toute erreur JavaScript.
Il enregistre aussi deux captures par langue : shots/menu-<langue>.png et shots/page-<langue>.png.

Installation (une seule fois) :
    pip install playwright
    playwright install chromium

Lancement, depuis la racine du dépôt :
    python tools/check.py            # français et anglais
    python tools/check.py en-US      # une seule langue
"""
import asyncio
import pathlib
import sys

from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()
SHOTS = ROOT / "shots"
NO_SHEET = ("Pas encore de fiche", "No cheat sheet yet", "No sheet yet")


async def check(p, locale):
    browser = await p.chromium.launch()
    ctx = await browser.new_context(locale=locale, viewport={"width": 1440, "height": 900})
    page = await ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    await page.goto(URL)
    await page.wait_for_timeout(900)
    lang = await page.evaluate("() => document.documentElement.lang")
    print(f"[{locale}] langue affichée : {lang}")

    problems = []
    lessons = await page.evaluate("() => [...document.querySelectorAll('.lbtn')].map(b => b.dataset.j)")
    for j in lessons:
        await page.evaluate(f"() => document.querySelector('.lbtn[data-j=\"{j}\"]').click()")
        await page.wait_for_timeout(120)
        nodes = await page.evaluate("() => [...document.querySelectorAll('#scene .n')].map(n => n.dataset.id)")
        for nid in nodes:
            await page.evaluate(
                f"() => document.querySelector('#scene .n[data-id=\"{nid}\"]')"
                ".dispatchEvent(new MouseEvent('click', {bubbles: true}))"
            )
            text = await page.evaluate("() => document.getElementById('ficheBody').innerText")
            if any(s in text for s in NO_SHEET):
                problems.append(f"leçon {j} : élément « {nid} » sans fiche")
        refs, links = await page.evaluate(
            "() => [document.querySelectorAll('#refs li').length,"
            " document.querySelectorAll('#stepBody .doclk a').length]"
        )
        if refs < 1 or links < 1:
            problems.append(f"leçon {j} : {refs} source(s), {links} lien(s) de doc")

    SHOTS.mkdir(exist_ok=True)
    await page.goto(URL + "#ingress")
    await page.wait_for_timeout(800)
    await page.click("#langBtn")
    await page.wait_for_timeout(300)
    await page.screenshot(path=SHOTS / f"menu-{locale}.png", clip={"x": 900, "y": 0, "width": 540, "height": 380})
    await page.keyboard.press("Escape")
    await page.screenshot(path=SHOTS / f"page-{locale}.png")

    print(f"[{locale}] {len(lessons)} leçons vérifiées")
    for pb in problems:
        print(f"[{locale}] PROBLÈME {pb}")
    for err in errors:
        print(f"[{locale}] ERREUR JS {err}")
    await browser.close()
    return not problems and not errors


async def main():
    locales = sys.argv[1:] or ["fr-FR", "en-US"]
    async with async_playwright() as p:
        results = [await check(p, loc) for loc in locales]
    print("OK" if all(results) else "ÉCHEC")
    sys.exit(0 if all(results) else 1)


asyncio.run(main())
