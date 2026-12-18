# Groq Audio

使用 Groq 雲端 API 的輕量 Windows 音檔轉錄與繁中翻譯工具。支援中文逐字稿，以及英文、日文、韓文、西班牙文逐段翻成繁中，保留原文與時間戳供核對。

## v0.2 Windows 測試版

目前 Windows 測試版為 **v0.2.0-beta.14**，支援公開 YouTube 單支影片／播放清單、本機長影音檔、中／英／日／韓／西五語、繁體中文文字輸出、時間戳、影片標題命名、API Key 記憶與三種用量模式。下載元件已更新，並加入 YouTube HTTP 403 單次重試；beta.14 修正 Windows 進度存檔，加入鎖定重試與遺留暫存恢復。

**[前往 Release 下載完整 Windows ZIP](https://github.com/ricklihow/groq-audio-transcriber/releases/tag/v0.2.0-beta.14)**。解壓後執行 `GroqAudio.exe`，保留旁邊的 `bin` 與 `third-party`。不需安裝 Python、FFmpeg 或 Node.js。詳細流程與限制見 [v0.2 測試說明](V02_LOCAL_TEST.md)。

第一次使用 Groq？將 [AI 逐步設定指南](AI_SETUP_GUIDE.md) 交給自己的 AI Agent，它會帶你完成帳號註冊、建立 API Key 與第一次轉錄；不需要把金鑰傳給 AI。

## 使用 Windows 執行檔

取得上述 Release 的完整 ZIP。儲存庫為 Public，可直接從 Release 下載完整 Windows ZIP。不需安裝 Python、FFmpeg 或本機 AI 模型。不要只下載原始碼 ZIP 或單獨複製 exe。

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

`original.txt`、`bilingual.txt` 與繁中稿使用同一份段落時間戳（如 `[65.25–69.50 秒]`）。beta.11 起中文文字輸出會在本機統一轉為繁體；原始 JSON 保留辨識字形。各模式按來源主要語言設定，不適合大量語言交替的音檔。辨識完整原始回應仍保存在 `transcription.json`。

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

使用 Python 3.10 以上（含 Tkinter）；先以 `python -m pip install -r requirements.txt` 安裝本機繁簡轉換套件。v0.2 另需 `bin` 中的媒體元件，或系統 PATH 中的 FFmpeg、FFprobe；YouTube 另需 yt-dlp 與 Node.js：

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

腳本建立 `.build-venv`，下載 PyInstaller 6.22.3 與 requirements.txt 相依套件，輸出 `dist/GroqAudio-v0.2-beta/GroqAudio.exe`，保留同資料夾的 `bin`，透過 `scripts/prepare_notices.py` 補入授權／來源說明，再產生完整 ZIP。只有開發者需要打包環境；一般使用者不需要。測試可執行 `python -m unittest discover -s tests -v`（先安裝 requirements.txt）（需 FFmpeg／FFprobe）。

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


## YouTube 播放清單（本機 beta.10 起）

1. 來源選擇「YouTube 播放清單」。
2. 貼上 `https://www.youtube.com/playlist?list=...`（也接受帶 `list=` 的 watch 網址），按「讀取 YouTube 資訊」。此步只讀取清單，不呼叫 Groq。
3. 確認清單名稱與項目數，選擇整批共用的語言、轉錄模型與 API 用量模式，按開始並確認。
4. 程式依清單順序，一支下載完並處理完才開始下一支；不會同時下載整份清單。每支影片各自輸出原文／譯文與時間戳，時間從該影片起點計算。
5. `outputs/playlists/<清單與設定識別碼>/playlist_report.txt` 提供結果索引與略過原因，旁邊的 `playlist_progress.json` 保存清單進度。各影片的實際結果仍在 `outputs` 下各自資料夾。

重複影片只處理一次。私人、刪除、直播或下載失敗的影片會記錄並略過；若清單本身無法公開讀取，則不開始。無法保證 YouTube 對匿名使用者隱藏的項目也能列出。動態 Mix、頻道及搜尋頁不支援。

遇到 Groq 轉錄／翻譯錯誤或無法恢復的額度限制時，停止剩餘清單並保留進度；短期限流仍倒數續跑。可按取消，之後重新讀取相同清單、選相同模型／語言／用量模式再開始。已完成且輸出檔仍存在的影片不再下載或呼叫 API；未完成影片沿用現有分段／翻譯快取。略過項目下次會重試。更改設定會建立另一份清單進度，並依現有影片快取規則處理。

清單可能很長，總長度與費用在列出清單時尚未完整取得；每片處理前會再次查詢公開狀態與長度。下載音訊會留在 `downloads`，清單越長可能使用越多磁碟空間，可在工作結束後清除下載暫存。混合多語言清單請依語言分開處理，目前整批採同一語言。

目前 Windows 測試版 Release 為 `v0.2.0-beta.14`，包含本節功能。


## 繁體中文輸出（本機 beta.11 起）

中文模式的 `original.txt`、`transcript.txt` 會在本機轉為繁體中文；各外語模式的繁中譯稿、雙語檔中的中文譯文與中文疑義說明也會統一轉為繁體。外語原文保留，時間戳不變。使用 OpenCC `s2tw` 台灣正體字轉換，不做額外翻譯或台灣詞彙改寫，不增加 Groq API 用量。

原始 `transcription.json` 與翻譯快取保留模型實際回應，可能仍有簡體字。既有文字結果不批次覆寫；重新執行相同來源／模型／語言／用量模式時，沿用完整快取重新匯出繁體文字。播放清單會建立新版輸出格式的進度索引，逐片沿用既有快取；若下載暫存已清除，可能需重新下載音訊以核對來源，但完整辨識／翻譯快取仍可使用。繁簡轉換可能有同形歧義，仍需回聽核對。

目前 Windows 測試版 Release 為 `v0.2.0-beta.14`，包含本節功能。


## 影片標題命名（本機 beta.12 起）

YouTube 結果資料夾以影片標題開頭，例如 `影片標題【中文逐字稿_完整版_轉錄_短識別碼】`，外語模式會顯示日翻中／英翻中等語言與節省／均衡／深入用量設定。短識別碼區分不同影片、音訊內容與處理設定，避免同名覆寫。標題會移除 Windows 不允許的字元並限制長度；標題日後改名時，既有結果仍沿用首次建立的名稱以保留進度。本機音檔維持以檔名命名。

播放清單進度資料夾也以清單標題開頭，尾端保留識別碼。同一來源重跑會尋找新版名稱並沿用原快取；遇到舊格式 YouTube 資料夾時會在 outputs 內重新命名，並更新清單進度及報告引用，既有文字與快取內容不變。若目的資料夾已存在則停止，不合併或覆寫。更新前請先關閉舊版程式。

開發者可用 `.build-venv/Scripts/python.exe scripts/rename_outputs.py --base dist/GroqAudio-v0.2-beta` 預覽既有資料夾整理，確認後加 `--apply` 套用；只處理有影片標題紀錄的舊格式結果，無需網路或 Groq API。

目前 Windows 測試版 Release 為 `v0.2.0-beta.14`，包含本節功能。


## YouTube HTTP 403 修正（本機 beta.13）

隨附 yt-dlp 更新至官方 2026.12.12 版，下載時已核對官方 SHA-256。音訊下載若收到 HTTP 403，程式會重新抽取影片連結、檢查可下載格式並從頭重試一次；仍失敗則顯示清楚的 YouTube 階段提示。此重試不使用 cookies、登入或會員權限，也不呼叫 Groq。清單模式會記錄該片下載失敗並繼續其他項目。

最近失敗目錄對應影片 TKXcmjo5nZg 已用更新後下載元件成功抓取約 10 KB 測試音訊；此為小段下載測試，並非全片下載／Groq 轉錄完成保證。YouTube 的地區、IP、機器人或影片權限限制仍可能導致 403，無法保證每片都能下載。

開發者可執行 `.build-venv/Scripts/python.exe scripts/update_downloader.py --apply` 更新下載元件，會核對官方校驗值並更新隨附來源與授權紀錄；之後需重新製作 ZIP。更新不變動 outputs。

目前 Windows 測試版 Release 為 `v0.2.0-beta.14`，包含本節功能。


## Windows 存檔與進度恢復（本機 beta.14）

原先固定使用 `.json.tmp`，替換正式檔案時可能遇到 Windows 存取拒絕。beta.14 改用唯一暫存檔名，關閉並同步檔案後再原子替換；遇到存取／共用鎖定錯誤會短暫重試（最多 6 次，等待總計約 2.5 秒）。持續失敗會保留原正式檔與新暫存檔，並提示可採取的操作，不會直接刪掉正式進度檔。

重新執行相同任務時，翻譯會驗證並讀回遺留的舊 `.json.tmp`、新版唯一暫存檔及完整回應，僅恢復格式與段落 ID 正確的資料，避免重送已完成的段落。正式進度的既有段落優先。不要刪除失敗時留下的暫存檔。磁碟空間不足等其他錯誤不會當成短期檔案鎖定反覆重試；永久權限問題仍需修正資料夾權限或移至可寫入位置。

54 項測試通過；本機錯誤樣本的 20 段暫存翻譯已驗證可恢復，未呼叫 Groq API。本節修正已納入 beta.14 Windows 測試版 Release。
