# v0.2 媒體元件與第三方聲明

v0.2 主程式透過獨立程序呼叫以下元件，不要求使用者另裝 Python：

- yt-dlp Windows standalone：官方 release，包含其他專案程式碼；此 standalone 組合作品適用 GPLv3+，不能只看原始 Python 專案的 Unlicense。https://github.com/yt-dlp/yt-dlp#licensing
- FFmpeg / FFprobe：本機 Gyan 8.1.1 full build，以 `--enable-gpl --enable-version3` 建置，非純 LGPL 版本。https://www.gyan.dev/ffmpeg/builds/
- Node.js 24.22.1：供 YouTube JavaScript challenge 使用；包含其第三方授權，見測試包的 `third-party/node-LICENSE.txt`。https://nodejs.org/
- Python、Tcl/Tk、PyInstaller：主程式執行環境由 PyInstaller 打包。https://pyinstaller.org/
- opencc-python-reimplemented 0.1.7：本機繁簡轉換與 OpenCC 字典（Apache-2.0）；授權隨附於 `third-party/OpenCC-LICENSE.txt`。https://github.com/yichen0831/opencc-python

測試包附元件版本、SHA-256 與授權文字，存於 `third-party`；另有 `SOURCE_LINKS.md` 提供二進位元件的上游來源、對應版本及建置資訊。此版透過 Public GitHub 儲存庫的 Release 提供測試。

這些元件各自的授權不會因本專案 No License 而消失，亦不會因其二進位檔放在同一 ZIP 而變成本專案自行擁有的程式碼。對原始碼的取得、修改與散布權利依各元件授權辦理。正式商業上架前仍需確認實際二進位檔及其相依套件的對應原始碼、必要聲明與其他義務，不應將此測試版視為完成商業發行審核的產品。
