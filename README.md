# KITKAT SINGH – API Connector (सादा वर्ज़न)

Owner / Developer: **KITKAT SINGH** · Telegram: @kitkat_singh_tg · https://t.me/kitkat_singh_official

तुम्हारा API URL जो है, उसी से असली response आता है; पुरानी branding हटती है, KITKAT SINGH branding लगती है, असली data वैसा ही रहता है। कोई storage / Redis / extra setting नहीं।

## सब कुछ `api/index.py` के ऊपर लिखा है
- `API_URLS` – तुम्हारे दोनों API URL (ऊपर वाले से शुरू; जिसमें असली data मिले वही दिया जाता है, नहीं तो अगला)
- `ADMIN_PASSWORD` – dashboard का password: `rajpankaj5354@gmali.com`
- `CLIENT_KEYS` – users की key: `7070107596`

**GitHub repo PRIVATE रखना** क्योंकि key और password code में हैं।

## Deploy
1. GitHub पर **Private** repo बनाओ, ZIP के अंदर की सारी files upload करो।
2. vercel.com → Add New → Project → वह repo Import → Deploy।
3. `https://तुम्हारा-project.vercel.app/` खोलो → password डालो → URL उसी box में दिखेगा → **Test Connection**।

## URL बदलना
GitHub पर `api/index.py` खोलकर `API_URLS` में URL बदलो और Save (Commit) करो; Vercel खुद दोबारा deploy कर देगा।

## Use
- `GET /number?key=7070107596&num=9876543210`
- `GET /registration?key=7070107596&reg=XX00XX0000`

`num`, `number`, `mobile`, `phone` में से कोई भी नाम चलेगा।

## Security
- API key सिर्फ server पर रहती है; response में दिखे तो `***` हो जाती है। Callers सेव की हुई key बदल नहीं सकते।
- localhost / private IP blocked। पुराना API extra authentication माँगे तो साफ error आता है, bypass नहीं होता।
- Personal data वाले API तभी चलाओ जब उसका अधिकार/अनुमति तुम्हारे पास हो।

## Branding हटाना
`credit, credits, powered_by, made_by, production_by, branding, telegram, joinchannel, studio` हर जगह हटते हैं; `owner, developer, dev, channel, author` सिर्फ top-level पर। कोई असली field हट रही हो तो `KEEP_KEYS` में उसका नाम डालो; और नाम हटाने हों तो `EXTRA_STRIP_KEYS` में।

## Local test
`pip install -r requirements.txt` फिर `python tests/test_app.py`
