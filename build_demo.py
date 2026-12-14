from pathlib import Path
ROOT=Path(__file__).resolve().parent
html=(ROOT/'web/index.html').read_text().replace('<link rel="stylesheet" href="styles.css">','<style>'+(ROOT/'web/styles.css').read_text()+'</style>')
html=html.replace('<script src="app.js"></script>','<script>window.MARKETTWIN_SNAPSHOT='+ (ROOT/'output/snapshot.json').read_text().replace('</','<\\/')+';</script><script>'+(ROOT/'web/app.js').read_text()+'</script>')
(ROOT/'demo.html').write_text(html)
