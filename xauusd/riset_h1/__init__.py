"""Riset H1: pembalikan sesudah lelang emas London sore, dan varian H1-T6.

Aturannya dari RENCANA_RISET_STRATEGI_BARU.md §2-§5, TERKUNCI pada 5395e35. Kode ini hanya
menuliskannya; aturan tidak boleh diubah di sini.

H1 sengaja tidak masuk `xauusd.strategies.REGISTRY`: CLI lama (`xauusd.run`, `xauusd.diagnostik`)
dan situs web tidak punya penjaga tahap di `penjaga.py`.

    python -m xauusd.riset_h1 hari --kalender <kalender.json>    # hari yang dilewati, tanpa data harga
    python -m xauusd.riset_h1 run --help                         # tertutup sampai U3 ada dan izin owner
"""

RENCANA_SHA = "5395e35c9c5744b62f1f119c9c79de96af2ae9d6"
