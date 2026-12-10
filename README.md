# Groq Audio

使用 Groq 雲端 API 的輕量 Windows 音檔轉錄與繁中翻譯工具。支援中文逐字稿、中文夾義大利語料理校訂、日文及英文逐段翻譯，保留原文與時間戳供核對。

第一次使用 Groq？將 [AI 逐步設定指南](AI_SETUP_GUIDE.md) 交給自己的 AI Agent，它會帶你完成帳號註冊、建立 API Key 與第一次轉錄；不需要把金鑰傳給 AI。

## 使用 Windows 執行檔

取得維護者提供的 `GroqAudio.exe`。本儲存庫目前為私人開發用途，尚未公開發布下載。不需安裝 Python、FFmpeg 或本機 AI 模型。

1. 將 exe 放在有寫入權限的資料夾，例如「下載」。
2. 建立自己的 [Groq API Key](https://console.groq.com/keys)，啟動工具並貼上金鑰。
3. 選取 24 MB 內的音檔，選擇模型與模式。
4. 按「開始轉錄與處理」，完成後至 exe 旁的 `outputs` 資料夾查看結果。

目前執行檔為 Windows x64 本機測試版，尚未簽署程式碼，尚未在另一台乾淨 Windows 電腦完整驗證。此原始碼儲存庫不包含 exe，發布前可先在本機 `dist` 試用。

## 模式與輸出

| 模式 | 用途 | 輸出 |
| --- | --- | --- |
| 中文：僅擷取逐字稿 | 中文為主，只辨識，不呼叫文字模型 | `original.txt`、附時間戳的 `transcript.txt` |
| 中文夾義大利語：繁中校訂 | 中文料理解說夾雜義大利語，保留外語拼字 | `original.txt`、`transcript_zh-TW.txt`、`bilingual.txt` |
| 日文：原文＋繁中翻譯 | 日文為主，指定日語辨識 | 日文原文、繁中譯稿、日中對照 |
| 英文：原文＋繁中翻譯 | 英文為主，指定英語辨識 | 英文原文、繁中譯稿、英中對照 |

各模式及模型分開儲存。`transcription.json` 保存辨識資料；`review_flags.json` 保存待核對標記。翻譯模式另保存批次快取及文字用量，重試會沿用已完成結果。

中文純轉錄保留模型輸出的字形，可能繁簡混用。中文料理模式不是通用中文校訂模式；英日模式也不適合大量語言交替的音檔。

## 模型與額度

- 語音：`whisper-large-v3`（預設）或 `whisper-large-v3-turbo`。
- 校訂／翻譯：`openai/gpt-oss-120b`，由 Groq 提供服務。
- 每位使用者使用自己的 Groq 金鑰、帳號額度與計費設定。免費額度與模型可用性以 [Groq Console](https://console.groq.com/) 為準。
- 本工具不自動重送失敗請求；逾時時服務端仍可能已經處理。

## 隱私與限制

音檔會上傳 Groq；校訂／翻譯模式也會將逐字稿送到 Groq。這不是離線 AI。金鑰只在本次執行記憶體中使用，不寫入檔案。工具不檢查帳號的零資料保留設定。

請勿上傳未經授權的機密、個資或受 NDA 限制的內容。請先確認公司政策、契約及 [Groq 資料政策](https://console.groq.com/docs/your-data)。`outputs` 是未加密的本機文字及 JSON，請留意同步、備份與共用電腦。

語音辨識與翻譯可能漏句、誤譯或產生不存在的內容。待核對標記只能協助檢查，沒有標記不代表正確。時間戳也可能有誤。正式字幕與會議紀錄仍需人工核對。

目前不支援長音檔自動切割、說話者辨識、SRT 匯出或通用多語言自動處理。日文及中文曾以少量樣本試用，英文模式尚待實際音檔驗證。

## 從原始碼執行

使用 Python 3.10 以上（含 Tkinter），只使用標準函式庫，不需額外套件：

```powershell
python groq_audio.py
```

Windows 也可以雙擊 `start_groq.cmd`。從原始碼執行時，結果存於程式旁的 `outputs`。

## 建立 Windows exe

在 Windows x64、已安裝 Python 的環境執行：

```powershell
./build_windows.ps1
```

腳本建立 `.build-venv`，下載 PyInstaller 6.22.3，輸出 `dist/GroqAudio.exe`。只有開發者需要打包環境；一般使用者不需要。

## 上傳 GitHub

只提交原始碼、啟動／建置腳本、README、AI 設定指南與 `.gitignore`。音檔、金鑰、outputs、建置環境與 exe 都已加入忽略規則。提交前仍應檢查實際待提交檔案；忽略規則不會移除已追蹤檔案。

exe 的發行與銷售方式由維護者另行安排，不要連同私人音檔或 outputs 一起打包。本儲存庫未提供開源授權（No License）。
