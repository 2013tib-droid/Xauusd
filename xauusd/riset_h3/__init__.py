"""Kode riset H3 (arah emas mengikuti perubahan imbal hasil riil AS) dan variannya H3-B.

Aturannya dikunci owner di `reports/riset_h3_yield_20261229/RENCANA_RISET_H3.md` §2–§5 dan §7 pada
commit `ace315d`. Kode ini hanya boleh menyesuaikan diri dengan aturan itu.

H3 sengaja tidak masuk `xauusd.strategies.REGISTRY`: strategi ini belum diuji, jadi tidak boleh
muncul di briefing, `xauusd.run`, `xauusd.diagnostik`, forward test atau situs web.
"""
