import torch
print('PROBE torch', torch.__version__, 'mps built', torch.backends.mps.is_built(), 'there', torch.backends.mps.is_available(), flush=True)
if torch.backends.mps.is_available():
    try:
        torch.manual_seed(1); x = torch.randn(400, 1024); w = torch.randn(1024, 1024) / 32; a = x @ w; b = (x.to('mps') @ w.to('mps')).cpu(); print('PROBE a product:', float((a - b).abs().max()), flush=True)
        F = torch.nn.functional; q, k, v = (torch.randn(1, 400, 1024).view(1, 400, 16, 64).transpose(1, 2) for _ in range(3)); a = F.scaled_dot_product_attention(q, k, v); b = F.scaled_dot_product_attention(q.to('mps'), k.to('mps'), v.to('mps')).cpu(); print('PROBE attention:', float((a - b).abs().max()), flush=True)
    except Exception as e: print('PROBE failed:', type(e).__name__, str(e)[:300], flush=True)
