# CONTOH. Salin ke luar worktree, isi, lalu minta persetujuan tertulis IQA dan owner atas SHA-256 berkasnya
# sebelum Pasang. Sesudah disetujui tidak boleh diubah. Nilai kosong ditolak alat.
# Tautan persetujuannya diberikan sebagai parameter Pasang, karena hash berkas ini harus ada lebih dulu.
@{
    Metode              = ''   # 'M-A' (V1b asli) atau 'M-B' (pelonggaran owner)
    DokumenMetodeSha256 = ''   # USULAN_METODE_B22D_20261223.md, akhir baris LF
    AlatSha             = ''   # commit 40 digit di worktree C:\QuantLab\wt-b22d
    ConfigSha256        = ''   # C:\QuantLab\config\vps.config.b22d.psd1
    RebootScriptSha256  = ''   # Reboot-B22d.ps1, akhir baris LF
    RebootUtc           = ''   # mis. 2026-12-26T04:00:00Z, detik bulat, 1-3 jam sesudah sampel pertama
    BuktiPenyedia       = ''   # wajib untuk M-A: rujukan bukti tertulis perbaikan jam awal
    BatasRebootS        = 360
    JendelaS            = 600
    AmbangS             = 0.1
    PlafonS             = 1.0
}
