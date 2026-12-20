# The AI assistant

The website's **"Any questions?"** box is answered by a tiny neural network that runs entirely in the visitor's browser. There's no server, no API key, and nothing typed is sent anywhere.

![The assistant on the website](img/website-chat.jpg)

## What kind of model it is

It's an **intent classifier**: it reads a question, decides which of 34 topics it belongs to, and shows that topic's prepared answer along with its confidence. It does not generate new text, so it can't invent wrong facts — but it also can't answer anything outside its topics.

```
question ─► normalize ─► 2,048 hashed n-gram features ─► 48 ReLU neurons ─► 34-way softmax ─► answer
```

| Part | Size |
|---|---|
| Input features | 2,048 (hashed) |
| Hidden layer | 48 neurons, ReLU |
| Output | 34 topics (33 real topics + `other`) |
| Parameters | ~100,000 |
| Weights file | `website/model.json`, ~140 KB (int8-quantized) |
| Training data | 245 example questions + 36 off-topic examples, augmented ×7 |

## Files

| File | Role |
|---|---|
| [`model/intents.py`](../model/intents.py) | The topics. Each is `(name, [example questions], answer)`. |
| [`model/train.py`](../model/train.py) | Builds features, trains the network with NumPy, writes `website/model.json`, prints test predictions. |
| [`website/model.json`](../website/model.json) | Labels, answers, suggestion questions, and quantized weights. |
| [`model/template.html`](../model/template.html) | Contains the JavaScript that runs the model (search for `tiny neural network`). |

## 1. Turning text into numbers

Both Python (training) and JavaScript (browser) run exactly the same steps:

1. **Lowercase** and replace anything that isn't `a-z` or `0-9` with a space.
2. **Stem** lightly: strip a trailing `ing`, `ed`, `es` or `s` from words longer than 4 letters (`packets` → `packet`).
3. **Make tokens**:
   - each word: `w:packet`
   - each pair of neighbouring words: `b:tcp_handshake`
   - each 3-letter chunk of each word, with boundary markers: `c:<pa`, `c:pac`, `c:ack`, `c:ket`, `c:et>` — these help with typos and word variants
4. **Hash** each token with 32-bit FNV-1a into one of 2,048 buckets and add 1 (0.3 for letter chunks).
5. **L2-normalize** the vector so long and short questions are on the same scale.

Hashing means there's no vocabulary list to ship: any word, even one never seen in training, lands in some bucket.

```js
const fnv = s => { let h = 0x811C9DC5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h; };
```

## 2. The network

```
h = ReLU(x · W1 + b1)      # x: 2048, W1: 2048×48
z = h · W2 + b2            # W2: 48×34
p = softmax(z)
```

The browser skips zero entries of `x` (a question only fills a few dozen of the 2,048 slots), so a prediction takes well under a millisecond.

## 3. Training

- **Data augmentation:** each example question is copied 6 more times with ~25% of words randomly dropped, and sometimes a filler prefix added ("can you tell me", "please", "hey"). This teaches the model that `how do i run it` and `run it` mean the same.
- **Off-topic class:** 36 unrelated questions (weather, jokes, recipes, "meaning of life" …) train an `other` topic so the model can say "I don't know".
- **Optimizer:** full-batch Adam, learning rate 0.01, L2 weight decay 1e-4, 1,200 steps, cross-entropy loss. Takes a few seconds on a laptop CPU.
- **Fixed seeds**, so retraining gives the same model.

After training, `train.py` prints predictions for questions that are *not* in the training data, for example:

```
   HOLDOUT         ip 1.00  what's TTL
   HOLDOUT      legal 0.96  is sniffing my own wifi ok
   HOLDOUT       stop 1.00  how do I stop it
   HOLDOUT raw_socket 1.00  what is a raw socket
   HOLDOUT      ports 1.00  what port does http use
```

## 4. Quantization

To keep the download small, each weight matrix is stored as signed 8-bit integers plus one scale factor:

```python
scale = max(abs(W)) / 127
stored = round(W / scale).astype(int8)     # base64 in model.json
```

The browser restores `W ≈ stored × scale`. Its predictions were checked against the full-precision Python model and match.

## 5. Answering

```
if confidence < 0.55, or topic is "other" with confidence < 0.9:
    "I'm not sure I understood" + the two most likely real topics as clickable suggestions
else if topic is "other":
    "I only know about this packet sniffer and basic networking…"
else:
    the topic's answer, plus "topic: X · NN% confident"
```

## Topics it knows

`greet`, `thanks`, `bye`, `what_is`, `how_works`, `run`, `root`, `os`, `filters`, `pcap`, `interface`, `demo`, `tcp`, `udp`, `handshake`, `flags`, `fin`, `icmp`, `ip`, `ethernet`, `struct`, `payload`, `https`, `legal`, `ipv6`, `duplicate`, `promisc`, `deps`, `compare`, `stop`, `raw_socket`, `ports`, `model` — plus `other`.

## Adding or improving a topic

1. Open [`model/intents.py`](../model/intents.py) and add an entry:

   ```python
   ("arp", ["what is arp", "how does arp work", "what is an arp request", "mac address lookup"],
    "ARP maps an IPv4 address to a MAC address on the local network ..."),
   ```

   Give at least 5–8 differently worded questions. If the model confuses two topics, add phrasings to the one that should win.

2. Retrain and rebuild:

   ```bash
   pip install -r requirements-dev.txt
   python3 model/train.py
   ```

3. Check the printed test predictions, then reload the website. If you changed the topic count, update the "34 topics" label in `model/template.html` and run `python3 model/build_site.py`.

## Limits

- It only *chooses* among fixed answers; it can't combine topics or answer follow-up questions that depend on the previous message.
- Unusual wording can land on the wrong topic. The confidence display and suggestions are there to make that visible.
- English only.

For open-ended answers you would replace it with a generative model (a hosted LLM API, or an in-browser model via something like transformers.js), at the cost of a much larger download or a server.
