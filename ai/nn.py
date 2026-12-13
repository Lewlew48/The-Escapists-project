"""Petites briques de reseau de neurones en NumPy (aucune dependance lourde).

Convolution 3x3 par ``im2col``, couches denses, ReLU, softmax et optimiseur
Adam. Tout est en float32 pour rester rapide sur un CPU modeste.
"""

import numpy as np


def he(shape, rng):
    fan_in = int(np.prod(shape[1:])) if len(shape) > 1 else shape[0]
    return (rng.standard_normal(shape) * np.sqrt(2.0 / max(1, fan_in))).astype(np.float32)


def zeros(shape):
    return np.zeros(shape, dtype=np.float32)


# -- convolution ------------------------------------------------------------
def im2col(x, k, stride, pad):
    n, c, h, w = x.shape
    hp, wp = h + 2 * pad, w + 2 * pad
    xp = np.pad(x, ((0, 0), (0, 0), (pad, pad), (pad, pad))) if pad else x
    oh = (hp - k) // stride + 1
    ow = (wp - k) // stride + 1
    cols = np.empty((n, c, k, k, oh, ow), dtype=np.float32)
    for i in range(k):
        i_max = i + stride * oh
        for j in range(k):
            j_max = j + stride * ow
            cols[:, :, i, j, :, :] = xp[:, :, i:i_max:stride, j:j_max:stride]
    cols = cols.transpose(0, 4, 5, 1, 2, 3).reshape(n * oh * ow, c * k * k)
    return cols, (n, c, h, w, oh, ow, k, stride, pad)


def col2im(cols, shape):
    n, c, h, w, oh, ow, k, stride, pad = shape
    cols = cols.reshape(n, oh, ow, c, k, k).transpose(0, 3, 4, 5, 1, 2)
    xp = np.zeros((n, c, h + 2 * pad, w + 2 * pad), dtype=np.float32)
    for i in range(k):
        i_max = i + stride * oh
        for j in range(k):
            j_max = j + stride * ow
            xp[:, :, i:i_max:stride, j:j_max:stride] += cols[:, :, i, j, :, :]
    return xp[:, :, pad:pad + h, pad:pad + w] if pad else xp


def conv_forward(x, w, b, stride=1, pad=0):
    cols, shape = im2col(x, w.shape[2], stride, pad)
    out = cols @ w.reshape(w.shape[0], -1).T + b
    n, c, h, wd, oh, ow, k, s, p = shape
    out = out.reshape(n, oh, ow, w.shape[0]).transpose(0, 3, 1, 2)
    return out, (cols, shape, w)


def conv_backward(dout, cache):
    cols, shape, w = cache
    n, c, h, wd, oh, ow, k, stride, pad = shape
    f = w.shape[0]
    d2 = dout.transpose(0, 2, 3, 1).reshape(-1, f)
    dw = (d2.T @ cols).reshape(w.shape)
    db = d2.sum(axis=0)
    dcols = d2 @ w.reshape(f, -1)
    dx = col2im(dcols, shape)
    return dx, dw.astype(np.float32), db.astype(np.float32)


# -- dense ------------------------------------------------------------------
def dense_forward(x, w, b):
    return x @ w + b, (x, w)


def dense_backward(dout, cache):
    x, w = cache
    return dout @ w.T, x.T @ dout, dout.sum(axis=0)


def relu(x):
    return np.maximum(x, 0.0, dtype=np.float32)


def relu_backward(dout, out):
    return dout * (out > 0)


def log_softmax(logits):
    shifted = logits - logits.max(axis=1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))


def softmax(logits):
    return np.exp(log_softmax(logits))


class Adam:
    def __init__(self, params, lr=1e-3, beta1=0.9, beta2=0.999, eps=1e-8):
        self.lr = lr
        self.b1, self.b2, self.eps = beta1, beta2, eps
        self.m = {k: np.zeros_like(v) for k, v in params.items()}
        self.v = {k: np.zeros_like(v) for k, v in params.items()}
        self.t = 0

    def step(self, params, grads):
        self.t += 1
        clip = np.sqrt(sum(float((g * g).sum()) for g in grads.values()))
        scale = 1.0 if clip <= 1.0 else 1.0 / (clip + 1e-9)
        for key, grad in grads.items():
            g = grad * scale
            self.m[key] = self.b1 * self.m[key] + (1 - self.b1) * g
            self.v[key] = self.b2 * self.v[key] + (1 - self.b2) * (g * g)
            mh = self.m[key] / (1 - self.b1 ** self.t)
            vh = self.v[key] / (1 - self.b2 ** self.t)
            params[key] -= self.lr * mh / (np.sqrt(vh) + self.eps)
