# =====================================================
# NeoMind AI – Complete from-scratch self-updating system
# Author: Seriki Yakub
# =====================================================

import os
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
import random
import re
import time
import glob

# Optional quantum simulation
use_qiskit = False
try:
    from qiskit import QuantumCircuit, Aer, execute
    use_qiskit = True
except:
    use_qiskit = False

# ------------------------------
# 1. Local-only project data
# ------------------------------
# Read data from this repository only. No cloning, pulling, or external
# repository synchronization is performed.
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

def iter_project_files(repo_path=PROJECT_ROOT):
    excluded_dirs = {".git", ".venv", "venv", "__pycache__", "node_modules",
                     "build", "dist", ".pytest_cache", ".mypy_cache"}
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = sorted(d for d in dirs if d not in excluded_dirs)
        for filename in sorted(files):
            if filename.endswith((".txt", ".md", ".py", ".json")):
                yield os.path.join(root, filename)

# ------------------------------
# 2️⃣ Numeric features extraction
# ------------------------------
def extract_numeric_features(repo_path):
    features = []
    for path in iter_project_files(repo_path):
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as handle:
                content = handle.read()
            features.append([
                content.count("\\n"), len(content.split()), len(content),
                content.count("def "), content.count("class "), content.count("#")
            ])
        except (OSError, UnicodeError):
            continue
    return features

def build_numeric_data():
    all_features = []
    all_features.extend(extract_numeric_features(PROJECT_ROOT))
    # pad/truncate to fixed size 16
    numeric_data = []
    for f in all_features:
        vec = f + [0]*(16 - len(f)) if len(f)<16 else f[:16]
        numeric_data.append(vec)
    return torch.tensor(numeric_data, dtype=torch.float)

numeric_data = build_numeric_data()
print(f"Numeric features shape: {numeric_data.shape}")

# ------------------------------
# 3️⃣ Text data loading & tokenization
# ------------------------------
def read_texts_from_repo(repo_path):
    texts = []
    for path in iter_project_files(repo_path):
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as handle:
                texts.append(handle.read())
        except (OSError, UnicodeError):
            continue
    return texts

def tokenize_texts(texts, vocab=None, max_len=32):
    if vocab is None:
        vocab = {}
    tokenized = []
    for text in texts:
        words = re.findall(r'\b\w+\b', text.lower())
        encoded = [vocab.setdefault(w, len(vocab)+1) for w in words]
        tokenized.append(encoded[:max_len])
    return tokenized, vocab

def build_text_data():
    all_texts = []
    all_texts.extend(read_texts_from_repo(PROJECT_ROOT))
    tokenized, vocab = tokenize_texts(all_texts)
    vocab_size = len(vocab)+1
    max_len = max((len(t) for t in tokenized), default=1)
    text_data = torch.zeros(len(tokenized), max_len, dtype=torch.long)
    for i, t in enumerate(tokenized):
        text_data[i, :len(t)] = torch.tensor(t)
    return text_data, vocab_size

text_data, vocab_size = build_text_data()
print(f"Text data shape: {text_data.shape}, vocab size: {vocab_size}")

# ------------------------------
# 4️⃣ Targets (self-supervised)
# ------------------------------
targets = numeric_data.clone()

# ------------------------------
# 5️⃣ Quantum-inspired scalar
# ------------------------------
def quantum_entropy_scalar(bits=2):
    if use_qiskit:
        qc = QuantumCircuit(bits, bits)
        for i in range(bits):
            qc.h(i)
        qc.measure(range(bits), range(bits))
        backend = Aer.get_backend("qasm_simulator")
        result = execute(qc, backend, shots=256).result()
        counts = result.get_counts()
        total = sum(counts.values())
        probs = [v/total for v in counts.values()]
        entropy = -sum(p * torch.log(torch.tensor(max(p,1e-12))) for p in probs)
        return 0.5 + (entropy.item()/bits)*0.5
    else:
        return 0.75 + (random.random()*0.5)

# ------------------------------
# 6️⃣ NeoMind network
# ------------------------------
class EDQBranch(nn.Module):
    def __init__(self):
        super().__init__()
        self.l1 = nn.Linear(16, 128)
        self.l2 = nn.Linear(128, 64)
        for l in (self.l1, self.l2):
            nn.init.xavier_uniform_(l.weight)
            nn.init.zeros_(l.bias)
    def forward(self, x):
        return F.gelu(self.l2(F.gelu(self.l1(x))))

class BrainBranch(nn.Module):
    def __init__(self, vocab_size):
        super().__init__()
        self.embed = nn.Embedding(vocab_size, 64, padding_idx=0)
        self.rnn = nn.GRU(64, 64, batch_first=True)
        nn.init.xavier_uniform_(self.rnn.weight_ih_l0)
        nn.init.zeros_(self.rnn.bias_ih_l0)
    def forward(self, x):
        x = self.embed(x)
        _, h = self.rnn(x)
        return F.gelu(h.squeeze(0))

class NeoMind(nn.Module):
    def __init__(self, vocab_size):
        super().__init__()
        self.edq = EDQBranch()
        self.brain = BrainBranch(vocab_size)
        self.fuse1 = nn.Linear(64+64, 128)
        self.fuse2 = nn.Linear(128, 16)
        for l in (self.fuse1, self.fuse2):
            nn.init.kaiming_normal_(l.weight)
            nn.init.zeros_(l.bias)
    def forward(self, x_num, x_text):
        q = quantum_entropy_scalar()
        n_feat = self.edq(x_num) * q
        t_feat = self.brain(x_text)
        fused = torch.cat([n_feat, t_feat], dim=1)
        x = F.gelu(self.fuse1(fused))
        x = self.fuse2(x)
        return x

# ------------------------------
# 7️⃣ Versioned weight saving
# ------------------------------
def save_weights_versioned(model, base_name="NeoMind_weights"):
    existing = glob.glob(f"{base_name}_v*.pth")
    if existing:
        versions = [int(re.search(r'_v(\d+)\.pth', f).group(1)) for f in existing]
        new_version = max(versions) + 1
    else:
        new_version = 1
    filename = f"{base_name}_v{new_version}.pth"
    torch.save(model.state_dict(), filename)
    print(f"✅ Weights saved: {filename}")
    return filename

# ------------------------------
# 8️⃣ Training function
# ------------------------------
def train(model, X_num, X_txt, Y, epochs=20, batch_size=32, lr=1e-3):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    optimizer = optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.MSELoss()
    n = X_num.size(0)
    indices = list(range(n))
    for epoch in range(epochs):
        random.shuffle(indices)
        epoch_loss = 0.0
        model.train()
        for i in range(0, n, batch_size):
            batch_idx = indices[i:i+batch_size]
            xb_num = X_num[batch_idx].to(device)
            xb_txt = X_txt[batch_idx].to(device)
            yb = Y[batch_idx].to(device)
            optimizer.zero_grad()
            out = model(xb_num, xb_txt)
            loss = loss_fn(out, yb)
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item() * xb_num.size(0)
        epoch_loss /= n
        print(f"Epoch {epoch+1:03d} | Loss: {epoch_loss:.6f}")
    save_weights_versioned(model)
    return model

# ------------------------------
# 9️⃣ Self-updating loop
# ------------------------------
CHECK_INTERVAL = 300  # seconds

# Automatic polling and autonomous retraining are disabled.

# ------------------------------
# 10️⃣ Entrypoint
# ------------------------------
if __name__ == "__main__":
    model = NeoMind(vocab_size)
    model = train(model, numeric_data, text_data, targets, epochs=30, batch_size=32)
    print("NeoMind training complete. No external synchronization is configured.")
