# Telegram JSON Reader

A local Windows reader for Telegram Desktop JSON exports. Search all conversations, jump to dates or replies, adjust text size, switch themes and drag the sidebar divider. No Telegram login or third-party Python packages.

## Start

1. Install Python 3.11 or newer for Windows with the Python launcher.
2. Extract this project into its own subfolder **inside a dedicated folder containing your trusted exports**. Keep each export's media folders beside its JSON.
3. Double-click **Open Telegram Reader.cmd** or run `py -3 -I reader.py`. Reopen after adding exports.

```text
Backups/
  account.json
  Weekend/result.json
  Weekend/photos/
  telegram-json-reader/reader.py
  telegram-json-reader/reader.html
  telegram-json-reader/Open Telegram Reader.cmd
```

Scroll near either end of a conversation to load more history without losing your place. Use Up/Down to switch chats, Ctrl+K or Ctrl+E to search chats and messages, and Ctrl+F to search within the current chat.

Click an image or PDF to open the original with the Windows default app. Set Photos and a desktop PDF viewer in Windows Default Apps if desired. Other supported attachments use the browser. Only open files you trust.

The parent folder is scanned recursively for JSON. Use one account per backup folder: overlapping chats are merged by type and ID, and messages by ID. The larger history supplies the primary text; matching exports can supply missing media. Unfinished single-chat exports may show only the complete messages before a parsing error. This is a reader, not a backup repair tool.

The interface uses Edge or your browser and a random loopback port. The server exits after five minutes without requests. The app stores theme.txt beside the code; message data stays in memory. Windows, browsers and viewers may retain history or recent files. Never commit private exports or screenshots.

Run `py -3 -m unittest test_native` for attachment checks. MIT licensed. Not affiliated with Telegram.
