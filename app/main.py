import sys

from app.core.db import mark_expired_inactive_all
from app.core.pipeline import run_pipeline
from app.fetchers.registry import BANK_FETCHERS


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def main(secilen=()):
    """Bütün bankaları, adı verilirse yalnız onları tarar; hata alanları döner.

    Axess ve Paraf GitHub'ın sunucularına yanıt vermediği için ayrıca
    Türkiye'deki bir bilgisayardan çalıştırılır:
        python -m app.main "Akbank Axess" "Paraf" "Paraf Premium"
    """
    bilinmeyen = [ad for ad in secilen if ad not in BANK_FETCHERS]
    if bilinmeyen:
        raise SystemExit(f"Bilinmeyen banka: {', '.join(bilinmeyen)}")

    hatali = []
    for bank_name, fetcher in BANK_FETCHERS.items():
        if secilen and bank_name not in secilen:
            continue
        print(f"\n=== {bank_name} ===")
        try:
            stats = run_pipeline(fetcher, bank_name)
            print(stats)
        except Exception as exc:
            print(f"{bank_name} failed: {exc}")
            hatali.append(bank_name)

    # Tur sonu: artık taranmayan kaynaklardaki süresi geçmiş kayıtlar da temizlensin.
    try:
        temizlenen = mark_expired_inactive_all()
        print(f"\n=== Süresi geçmiş kampanya temizliği: {temizlenen} kayıt pasiflendi ===")
    except Exception as exc:
        print(f"Süresi geçmiş temizliği başarısız: {exc}")

    return hatali


if __name__ == "__main__":
    # Tam turda tek bankanın hatası yayını durdurmaz; seçili bankalarda ise
    # çıkış kodu hatayı bildirir.
    if main(sys.argv[1:]) and sys.argv[1:]:
        sys.exit(1)
