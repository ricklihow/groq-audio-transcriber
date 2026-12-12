# Groq Audio

使用 Groq 雲端 API 的輕量 Windows 音檔轉錄與繁中翻譯工具。支援中文逐字稿，以及英文、日文、韓文、西班牙文逐段翻成繁中，保留原文與時間戳供核對。

## v0.2 Windows 測試版

支援 YouTube 公開單支影片網址、音訊擷取、本機長影音檔自動分段、進度續跑及取消。目前測試版 **v0.2.0-beta.9** 提供中／英／日／韓／西五語模式、原文與雙語時間戳、Windows API Key 自動記憶，以及節省 token／均衡／深入推理三種 API 用量模式。

**[前往 Release 下載完整 Windows ZIP](https://github.com/ricklihow/groq-audio-transcriber/releases/tag/v0.2.0-beta.9)**。解壓後執行 `GroqAudio.exe`，保留旁邊的 `bin` 與 `third-party`。不需安裝 Python、FFmpeg 或 Node.js。詳細流程與限制見 [v0.2 測試說明](V02_LOCAL_TEST.md)。

第一次使用 Groq？將 [AI 逐步設定指南](AI_SETUP_GUIDE.md) 交給自己的 AI Agent，它會帶你完成帳號註冊、建立 API Key 與第一次轉錄；不需要把金鑰傳給 AI。

## 使用 Windows 執行檔

取得上述 Release 的完整 ZIP。儲存庫為 Private，需受邀並登入有權限的 GitHub 帳號才能下載。不需安裝 Python、FFmpeg 或本機 AI 模型。不要只下載原始碼 ZIP 或單獨複製 exe。

1. 完整解壓 ZIP，將整個資料夾放在有寫入權限的位置，例如「下載」。
2. 建立自己的 [Groq API Key](https://console.groq.com/keys)，啟動工具並貼上金鑰。
3. v0.1 選取 24 MB 內的音檔；v0.2 可選本機長影音檔，或先讀取 YouTube 單支影片資訊，再選模型與模式。
4. 按「開始轉錄與處理」，完成後至 exe 旁的 `outputs` 資料夾查看結果。

目前執行檔為 Windows x64 測試版，尚未簽署程式碼，尚未在另一台乾淨 Windows 電腦完整驗證。二進位 ZIP 放在 Release，不提交到原始碼清單。

## 模式與輸出

| 模式 | 用途 | 輸出 |
| --- | --- | --- |
| 中文：僅擷取逐字稿 | 中文為主，只辨識，不呼叫文字模型 | 附時間戳的 `original.txt`、`transcript.txt` |
| 英文：原文＋繁中翻譯 | 英文為主，指定英語辨識 | 英文原文、繁中譯稿、英中對照 |
| 日文：原文＋繁中翻譯 | 日文為主，指定日語辨識 | 日文原文、繁中譯稿、日中對照 |
| 韓文：原文＋繁中翻譯 | 韓文為主，指定韓語辨識 | 韓文原文、繁中譯稿、韓中對照 |
| 西班牙文：原文＋繁中翻譯 | 西班牙文為主，指定西語辨識 | 西文原文、繁中譯稿、西中對照 |

各模式及模型分開儲存。`transcription.json` 保存辨識資料；`review_flags.json` 保存待核對標記。翻譯模式另保存批次快取及文字用量，重試會沿用已完成結果。

`original.txt`、`bilingual.txt` 與繁中稿使用同一份段落時間戳（如 `[65.25–69.50 秒]`）。中文純轉錄保留模型輸出的字形，可能繁簡混用。各模式按來源主要語言設定，不適合大量語言交替的音檔。辨識完整原始回應仍保存在 `transcription.json`。

## 模型與額度

- 語音：`whisper-large-v3`（預設）或 `whisper-large-v3-turbo`。
- 校訂／翻譯：`openai/gpt-oss-120b`，由 Groq 提供服務。
- 每位使用者使用自己的 Groq 金鑰、帳號額度與計費設定。免費額度與模型可用性以 [Groq Console](https://console.groq.com/) 為準。
- beta.6 使用低推理、共用結構定義、依文字量設定輸出上限及未完成內容的適量拆分，以降低不必要的 token 消耗；並依回應標頭與用量預先節流。實際節省比例及品質待音檔測試。
- 仍遇到短期 HTTP 429 時顯示倒數並有限度自動續跑；每日額度或原因不明時停止並保留進度。可查看詳細限流紀錄。網路逾時不自動重送，因服務端可能已經處理。

## 隱私與限制

音檔會上傳 Groq；校訂／翻譯模式也會將逐字稿送到 Groq。這不是離線 AI。beta.8 起，API Key 輸入後自動儲存至目前 Windows 使用者的認證管理員，下次啟動自動載入；不寫入專案或 ZIP。按「清除已儲存金鑰」可刪除本機記憶，不會撤銷 Groq 端金鑰。更新或移動程式仍可沿用；換電腦或 Windows 使用者需重新輸入。工具不檢查帳號的零資料保留設定。

請勿上傳未經授權的機密、個資或受 NDA 限制的內容。請先確認公司政策、契約及 [Groq 資料政策](https://console.groq.com/docs/your-data)。`outputs` 是未加密的本機文字及 JSON，請留意同步、備份與共用電腦。

語音辨識與翻譯可能漏句、誤譯或產生不存在的內容。待核對標記只能協助檢查，沒有標記不代表正確。時間戳也可能有誤。正式字幕與會議紀錄仍需人工核對。

v0.2 支援長音檔自動切割；仍不支援說話者辨識、SRT 匯出或通用多語言自動處理。日文及中文曾以少量樣本試用；英文、韓文及西班牙文的實際品質仍待音檔驗證。

## 從原始碼執行

使用 Python 3.10 以上（含 Tkinter），Python 程式只使用標準函式庫。v0.2 另需 `bin` 中的媒體元件，或系統 PATH 中的 FFmpeg、FFprobe；YouTube 另需 yt-dlp 與 Node.js：

```powershell
python groq_audio.py
```

Windows 也可以雙擊 `start_groq.cmd`。從原始碼執行時，結果存於程式旁的 `outputs`。

## 建立 Windows exe

在 Windows x64、已安裝 Python 的環境執行：

先執行 `python scripts/prepare_media.py` 準備本機測試媒體元件。此開發腳本下載官方 yt-dlp 並驗證上游 SHA-256，從建置機 PATH 複製 FFmpeg、FFprobe 與 Node.js（目前版本預期 Gyan 8.1.1 full build 與 Node.js 24.22.1）。第三方授權及本機測試限制見 [THIRD_PARTY.md](THIRD_PARTY.md)。一般使用者不需執行此腳本。

```powershell
./build_windows.ps1
```

腳本建立 `.build-venv`，下載 PyInstaller 6.22.3，輸出 `dist/GroqAudio-v0.2-beta/GroqAudio.exe`，保留同資料夾的 `bin`，透過 `scripts/prepare_notices.py` 補入授權／來源說明，再產生完整 ZIP。只有開發者需要打包環境；一般使用者不需要。測試可執行 `python -m unittest discover -s tests -v`（需 FFmpeg／FFprobe）。

## 上傳 GitHub

只提交原始碼、啟動／建置腳本、README、AI 設定指南與 `.gitignore`。音檔、金鑰、outputs、建置環境與 exe 都已加入忽略規則。提交前仍應檢查實際待提交檔案；忽略規則不會移除已追蹤檔案。

exe 的發行與銷售方式由維護者另行安排，不要連同私人音檔或 outputs 一起打包。本儲存庫未提供開源授權（No License）。


## API 用量模式（beta.9 起）

| 模式 | 翻譯推理 | 預先節流目標 | 適用情境 |
| --- | --- | --- | --- |
| 節省 token（預設） | low | 回應 TPM 的 70% | 免費額度、日常翻譯 |
| 均衡 | medium | 回應 TPM 的 90% | 額度較充裕，容許更多推理與較寬裕批次 |
| 深入推理 | high | 回應 TPM 的 90% | 想比較較多推理的譯文，可接受更慢與較高用量 |

較高推理不保證翻譯更好；輸出上限也不等於實際收費。模式不會升級帳號或解除限流，付費帳號仍依 Groq 實際限制倒數等待。缺少額度標頭時仍採保守估計；純中文僅轉錄不受此選項影響。

同一來源／轉錄模型／語言共用已辨識原文；均衡與深入推理的翻譯分別寫入 `-balanced`／`-thorough` 輸出資料夾。切換模式會重新翻譯（會耗額度），同模式重跑才沿用該模式翻譯。節省模式沿用既有輸出；不會刪除或覆蓋其他模式譯文。模式每次開啟預設為節省 token，API Key 記憶功能保留。

參數依據：[Groq 推理說明](https://console.groq.com/docs/reasoning)、[限流說明](https://console.groq.com/docs/rate-limits)。實際品質、速度與成本尚待使用者音檔比較，測試不發送付費請求。
