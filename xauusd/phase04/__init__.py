"""Integrasi Phase 04 (tahap 10): trade replay 03C -> aliran unit simulator USD 100.

Paket ini sengaja berada di luar `xauusd/research/` supaya digest `source_tree` yang
dibekukan di registry walk-forward tidak berubah. Ia tidak menghasilkan sinyal, tidak
mengubah eksekusi 03C, dan tidak membuka gerbang historis: `run_fold` tetap menolak
sumber selain `synthetic` sampai ada otorisasi dan kualifikasi data.

Status: IMPLEMENTED — AWAITING VALIDATION. Semua keluaran yang bisa dibuat sekarang
berlabel SYNTHETIC dan bukan bukti edge atau profitabilitas.
"""
