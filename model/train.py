"""Train the tiny Q&A model: hashed n-gram features -> 48 ReLU -> softmax over topics."""
import json, os, re, random, base64
import numpy as np
from intents import INTENTS

D, HID = 2048, 48
OTHER = ["what's the weather today", "tell me a joke", "who won the game", "recipe for pancakes",
         "what is the capital of france", "write me a poem", "how tall is mount everest",
         "best movie of all time", "what time is it", "how do i lose weight", "play some music",
         "translate this to spanish", "what is the stock price", "help me with my homework essay",
         "who is the president", "how do i bake bread", "what is love", "sing a song", "what is the meaning of life", "how old are you", "do you like pizza", "what should i eat for dinner", "how far is the moon", "who invented the telephone", "what is quantum physics", "recommend a book", "how do i learn guitar", "is it going to rain", "what is my name", "what is the best car", "how do i fix my bike", "tell me about dinosaurs"]
OTHER_ANS = ("I'm a small model that only knows about this packet sniffer and basic networking, "
             "so I can't answer that one. Try asking how it works, how to run it, or what the demo captured.")


def fnv(s):
    h = 0x811C9DC5
    for ch in s:
        h ^= ord(ch); h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def feats(text):
    words = [stem(w) for w in re.sub(r"[^a-z0-9]+", " ", text.lower()).split()]
    out = ["w:" + w for w in words] + ["b:" + a + "_" + b for a, b in zip(words, words[1:])]
    for w in words:
        p = "<" + w + ">"
        out += ["c:" + p[i:i + 3] for i in range(len(p) - 2)]
    v = np.zeros(D, np.float32)
    for t in out:
        v[fnv(t) % D] += 1.0 if t[0] != "c" else 0.3
    n = np.linalg.norm(v)
    return v / n if n else v


labels = [i[0] for i in INTENTS] + ["other"]
answers = [i[2] for i in INTENTS] + [OTHER_ANS]
data = [(q, k) for k, (_, qs, _) in enumerate(INTENTS) for q in qs] + [(q, len(INTENTS)) for q in OTHER]

rng = random.Random(0)
X, Y = [], []
for q, k in data:
    X.append(feats(q)); Y.append(k)
    ws = q.split()
    for _ in range(6):                        # word-dropout + filler augmentation
        keep = [w for w in ws if rng.random() > 0.25] or ws
        if rng.random() < 0.4:
            keep = rng.choice([["can", "you", "tell", "me"], ["please"], ["so"], ["i", "wonder"], ["hey"]]) + keep
        X.append(feats(" ".join(keep))); Y.append(k)
X, Y = np.array(X), np.array(Y)
C = len(labels)
nr = np.random.default_rng(0)
W1 = nr.normal(0, 0.1, (D, HID)).astype(np.float32); b1 = np.zeros(HID, np.float32)
W2 = nr.normal(0, 0.1, (HID, C)).astype(np.float32); b2 = np.zeros(C, np.float32)
params = [W1, b1, W2, b2]; m = [np.zeros_like(p) for p in params]; v = [np.zeros_like(p) for p in params]
lr, l2 = 0.01, 1e-4
for step in range(1, 1201):
    h = np.maximum(X @ W1 + b1, 0); z = h @ W2 + b2
    z -= z.max(1, keepdims=True); p = np.exp(z); p /= p.sum(1, keepdims=True)
    g = p.copy(); g[np.arange(len(Y)), Y] -= 1; g /= len(Y)
    gW2 = h.T @ g + l2 * W2; gb2 = g.sum(0)
    gh = g @ W2.T; gh[h <= 0] = 0
    gW1 = X.T @ gh + l2 * W1; gb1 = gh.sum(0)
    for i, gr in enumerate([gW1, gb1, gW2, gb2]):
        m[i] = 0.9 * m[i] + 0.1 * gr; v[i] = 0.999 * v[i] + 0.001 * gr * gr
        params[i] -= lr * (m[i] / (1 - 0.9 ** step)) / (np.sqrt(v[i] / (1 - 0.999 ** step)) + 1e-8)
    if step % 300 == 0:
        print(step, "loss", float(-np.log(p[np.arange(len(Y)), Y] + 1e-9).mean()), "acc", float((p.argmax(1) == Y).mean()))


def predict(q):
    h = np.maximum(feats(q) @ W1 + b1, 0); z = h @ W2 + b2; p = np.exp(z - z.max()); p /= p.sum()
    k = int(p.argmax()); return labels[k], float(p[k])


# int8 quantise for a small download
def q8(a):
    s = float(np.abs(a).max()) / 127
    return {"s": s, "shape": list(a.shape), "d": base64.b64encode(np.round(a / s).astype(np.int8).tobytes()).decode()}

json.dump({"D": D, "labels": labels, "answers": answers,
           "suggest": {i[0]: i[1][0] for i in INTENTS},
           "W1": q8(W1), "b1": b1.round(4).tolist(), "W2": q8(W2), "b2": b2.round(4).tolist()},
          open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "website", "model.json"), "w"))

TESTS = ["how do I filter for http traffic on port 80", "why do I need root?", "can this read my https traffic",
         "what's a pcap", "explain the tcp handshake", "does it run on my macbook", "what was in your demo video",
         "is it legal to sniff wifi at a coffee shop", "what does FIN mean", "how do i install it",
         "what is the weather like", "how is it better than wireshark", "why did an icmp packet show up",
         "what does the exclamation mark in struct mean", "how do i save to a file", "are you gpt"]
for t in TESTS:
    print(f"{predict(t)[0]:>10} {predict(t)[1]:.2f}  {t}")
for t in ["why did the ICMP packet show up","how many packets did the demo catch","what's TTL","is sniffing my own wifi ok","how do I stop it","what is a raw socket","does it need wireshark","what port does http use"]:
    print(f"   HOLDOUT {predict(t)[0]:>10} {predict(t)[1]:.2f}  {t}")
