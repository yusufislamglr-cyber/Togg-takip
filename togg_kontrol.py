"""Togg sipariş sayfasını bir kez kontrol eder; değişiklik varsa ntfy ile bildirir.
GitHub Actions bunu her 5 dakikada bir çalıştırır."""
import json
import os
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

URL = "https://www.togg.com.tr/order"
KANAL = os.environ["NTFY_KANAL"]
KAYIT = Path("togg_son_hal.json")


def bildir(baslik, mesaj):
    requests.post(
        "https://ntfy.sh/",
        json={"topic": KANAL, "title": baslik, "message": mesaj[:1500],
              "priority": 5, "click": URL},
        timeout=20,
    ).raise_for_status()


def sayfayi_oku():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        try:
            sayfa = tarayici.new_page(locale="tr-TR")
            cevap = sayfa.goto(URL, timeout=60000)
            if cevap is None or not cevap.ok:
                raise RuntimeError("Sayfa açılamadı")
            sayfa.wait_for_timeout(8000)
            metin = sayfa.inner_text("body")
        finally:
            tarayici.close()
    satirlar = sorted({s.strip() for s in metin.splitlines() if s.strip()})
    if len(satirlar) < 5:
        raise RuntimeError("Sayfa boş ya da engellenmiş görünüyor")
    return satirlar


def main():
    durum = {"satirlar": None, "hata": 0}
    if KAYIT.exists():
        durum = json.loads(KAYIT.read_text(encoding="utf-8"))
    try:
        yeni = sayfayi_oku()
    except Exception as hata:
        durum["hata"] += 1
        print("Hata:", hata)
        if durum["hata"] == 6:  # yaklaşık 30 dakika üst üste hata
            bildir("Togg takip sorunu", f"Sayfa uzun süredir okunamıyor: {hata}")
        KAYIT.write_text(json.dumps(durum, ensure_ascii=False), encoding="utf-8")
        return
    eski = durum["satirlar"]
    if eski is None:
        bildir("Togg takip kuruldu", "Bulut takibi çalışıyor, bildirimler bu kanaldan gelecek.")
    else:
        eklenen = [s for s in yeni if s not in eski]
        silinen = [s for s in eski if s not in yeni]
        if eklenen or silinen:
            ozet = "\n".join(["+ " + s for s in eklenen[:10]] +
                             ["- " + s for s in silinen[:10]])
            bildir("Togg sayfası değişti!", ozet)
    KAYIT.write_text(json.dumps({"satirlar": yeni, "hata": 0}, ensure_ascii=False),
                     encoding="utf-8")


if __name__ == "__main__":
    main()
