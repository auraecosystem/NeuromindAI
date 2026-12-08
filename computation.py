"""NeoMind attention primitives: rotary embeddings and local causal attention."""
import math

import torch
import torch.nn as nn
import torch.nn.functional as F


def apply_rope(q, k, seq_len=None, rope_theta=10000.0, rope_scaling=None,
               position_offset=0):
    """Apply RoPE to q and k shaped (batch, heads, sequence, head_dim)."""
    if q.ndim != 4 or k.ndim != 4:
        raise ValueError("q and k must be four-dimensional")
    if q.shape[0] != k.shape[0] or q.shape[-1] != k.shape[-1]:
        raise ValueError("q and k must share batch size and head dimension")
    dim = q.shape[-1]
    if dim % 2:
        raise ValueError("RoPE requires an even head dimension")
    if rope_theta <= 0:
        raise ValueError("rope_theta must be positive")

    inv_freq = 1.0 / (rope_theta ** (
        torch.arange(0, dim, 2, device=q.device, dtype=torch.float32) / dim
    ))
    if rope_scaling:
        factor = rope_scaling.get("factor", 1.0)
        if factor <= 0:
            raise ValueError("rope scaling factor must be positive")
        inv_freq = inv_freq / factor

    q_len, k_len = q.shape[-2], k.shape[-2]
    q_positions = torch.arange(position_offset, position_offset + q_len,
                               device=q.device, dtype=torch.float32)
    k_offset = position_offset - max(0, q_len - k_len)
    k_positions = torch.arange(k_offset, k_offset + k_len,
                               device=q.device, dtype=torch.float32)

    def rotate(x, positions):
        freqs = torch.outer(positions, inv_freq)
        cos = freqs.cos().to(dtype=x.dtype)[None, None, :, :]
        sin = freqs.sin().to(dtype=x.dtype)[None, None, :, :]
        even, odd = x[..., 0::2], x[..., 1::2]
        return torch.stack((even * cos - odd * sin,
                            even * sin + odd * cos), dim=-1).flatten(-2)

    return rotate(q, q_positions), rotate(k, k_positions)


def _expand_kv_heads(q, k, v):
    q_heads, kv_heads = q.shape[1], k.shape[1]
    if kv_heads != v.shape[1]:
        raise ValueError("k and v must have equal head counts")
    if q_heads == kv_heads:
        return k, v
    if q_heads % kv_heads:
        raise ValueError("query heads must be divisible by key/value heads")
    repeats = q_heads // kv_heads
    return k.repeat_interleave(repeats, dim=1), v.repeat_interleave(repeats, dim=1)


def sliding_window_attention(q, k, v, window_size, mask=None, causal=True):
    """Local attention for tensors shaped (batch, heads, sequence, head_dim)."""
    if window_size is not None and window_size < 1:
        raise ValueError("window_size must be positive")
    k, v = _expand_kv_heads(q, k, v)
    batch, heads, q_len, dim = q.shape
    k_len = k.shape[-2]
    if v.shape[-2] != k_len or v.shape[-1] != dim:
        raise ValueError("k and v sequence/head dimensions must match")
    q_offset = max(0, k_len - q_len)
    key_positions = torch.arange(k_len, device=q.device)
    outputs = []
    for i in range(q_len):
        query_position = q_offset + i
        allowed = torch.ones(k_len, dtype=torch.bool, device=q.device)
        if causal:
            allowed &= key_positions <= query_position
        if window_size is not None:
            allowed &= key_positions >= query_position - window_size + 1
        scores = torch.matmul(q[:, :, i:i + 1, :],
                              k.transpose(-2, -1)) / math.sqrt(dim)
        scores = scores.masked_fill(~allowed[None, None, None, :],
                                    torch.finfo(scores.dtype).min)
        if mask is not None:
            current_mask = mask
            if current_mask.ndim == 2:
                current_mask = current_mask[:, None, None, :]
            elif current_mask.ndim == 3:
                current_mask = current_mask[:, None, :, :]
            if current_mask.shape[-2] > 1:
                current_mask = current_mask[..., i:i + 1, :]
            scores = scores.masked_fill(current_mask == 0,
                                        torch.finfo(scores.dtype).min)
        outputs.append(torch.matmul(F.softmax(scores, dim=-1), v))
    return torch.cat(outputs, dim=2) if outputs else torch.empty_like(q)


class NeoMindAttention(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.num_heads = config.num_attention_heads
        self.num_kv_heads = getattr(config, "num_key_value_heads", self.num_heads)
        if self.num_heads % self.num_kv_heads:
            raise ValueError("attention heads must be divisible by key/value heads")
        if config.hidden_size % self.num_heads:
            raise ValueError("hidden_size must be divisible by attention heads")
        self.head_dim = config.hidden_size // self.num_heads
        self.scale = self.head_dim ** -0.5
        self.window_size = getattr(config, "sliding_window", None)
        self.q_proj = nn.Linear(config.hidden_size, self.num_heads * self.head_dim)
        self.k_proj = nn.Linear(config.hidden_size, self.num_kv_heads * self.head_dim)
        self.v_proj = nn.Linear(config.hidden_size, self.num_kv_heads * self.head_dim)
        self.out_proj = nn.Linear(config.hidden_size, config.hidden_size)
        self.attn_dropout = nn.Dropout(getattr(config, "attention_dropout", 0.0))
        self.resid_dropout = nn.Dropout(getattr(config, "resid_pdrop", 0.0))
        self.rope_theta = getattr(config, "rope_theta", 10000.0)
        self.rope_scaling = getattr(config, "rope_scaling", None)

    def forward(self, x, mask=None, past_kv=None):
        batch, seq_len, hidden = x.shape
        q = self.q_proj(x).view(batch, seq_len, self.num_heads,
                                self.head_dim).transpose(1, 2)
        k = self.k_proj(x).view(batch, seq_len, self.num_kv_heads,
                                self.head_dim).transpose(1, 2)
        v = self.v_proj(x).view(batch, seq_len, self.num_kv_heads,
                                self.head_dim).transpose(1, 2)

        past_len = past_kv[0].shape[2] if past_kv is not None else 0
        q, k = apply_rope(q, k, seq_len=seq_len, rope_theta=self.rope_theta,
                          rope_scaling=self.rope_scaling, position_offset=past_len)
        if past_kv is not None:
            k = torch.cat((past_kv[0], k), dim=2)
            v = torch.cat((past_kv[1], v), dim=2)

        if self.window_size is not None:
            context = sliding_window_attention(q, k, v, self.window_size,
                                               mask=mask, causal=True)
        else:
            k_expanded, v_expanded = _expand_kv_heads(q, k, v)
            scores = torch.matmul(q, k_expanded.transpose(-2, -1)) * self.scale
            q_positions = torch.arange(past_len, past_len + seq_len, device=x.device)
            k_positions = torch.arange(k.shape[2], device=x.device)
            causal = k_positions[None, :] <= q_positions[:, None]
            scores = scores.masked_fill(~causal[None, None, :, :],
                                        torch.finfo(scores.dtype).min)
            if mask is not None:
                current_mask = mask
                if current_mask.ndim == 2:
                    current_mask = current_mask[:, None, None, :]
                elif current_mask.ndim == 3:
                    current_mask = current_mask[:, None, :, :]
                scores = scores.masked_fill(current_mask == 0,
                                            torch.finfo(scores.dtype).min)
            probs = self.attn_dropout(F.softmax(scores, dim=-1))
            context = torch.matmul(probs, v_expanded)

        output = self.out_proj(context.transpose(1, 2).contiguous().view(
            batch, seq_len, hidden))
        return self.resid_dropout(output), (k, v)
