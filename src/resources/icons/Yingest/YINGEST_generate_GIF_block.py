import numpy as np
from PIL import Image, ImageFilter
import os
import glob

BASE_ORIG = np.array([
    [147, 73, 72],
    [88, 140, 127],
    [172, 189, 137],
    [242, 181, 118],
    [220, 107, 91],
],
                     dtype=np.float64)

BASE_COLORS = BASE_ORIG.copy()

FEATHER_RADIUS = 4.0


def compute_colors(t, T):
    pi = np.pi
    w = (5 * pi) / T * t
    y = np.zeros(5, dtype=np.float64)

    if t <= (T / 5):
        y[0] = 0.5 * np.sin(w + pi / 2) + 0.5
        y[1] = 0.5 * np.sin(w - pi / 2) + 0.5
    elif t <= (2 * T / 5):
        y[1] = 0.5 * np.sin(w - pi / 2) + 0.5
        y[2] = 0.5 * np.sin(w - 3 * pi / 2) + 0.5
    elif t <= (3 * T / 5):
        y[2] = 0.5 * np.sin(w - 3 * pi / 2) + 0.5
        y[3] = 0.5 * np.sin(w - 5 * pi / 2) + 0.5
    elif t <= (4 * T / 5):
        y[3] = 0.5 * np.sin(w - 5 * pi / 2) + 0.5
        y[4] = 0.5 * np.sin(w - 7 * pi / 2) + 0.5
    else:
        y[4] = 0.5 * np.sin(w - 7 * pi / 2) + 0.5
        y[0] = 0.5 * np.sin(w - pi / 2) + 0.5

    colors = np.zeros((5, 3), dtype=np.float64)
    for i in range(5):
        base_idx = (np.arange(5) + i) % 5
        for c in range(3):
            colors[i, c] = np.sum(BASE_COLORS[base_idx, c] * y)

    return np.clip(colors, 0, 255).astype(np.uint8)


def build_region_map_by_color(arr256):
    h, w = arr256.shape[:2]
    alpha = arr256[:, :, 3].astype(np.float64) / 255.0
    rgb = arr256[:, :, :3].astype(np.float64)

    BASE_REMAP = BASE_ORIG.copy()

    valid_mask = alpha > 0.3

    region_map = np.full((h, w), -1, dtype=np.int32)

    dists = np.zeros((h, w, 5), dtype=np.float64)
    for k in range(5):
        diff = rgb - BASE_REMAP[k]
        dists[:, :, k] = np.sqrt(np.sum(diff**2, axis=2))

    best_k = np.argmin(dists, axis=2)

    for k in range(5):
        region_map[valid_mask & (best_k == k)] = k

    return region_map, alpha


def build_feathered_alpha(arr256, feather=FEATHER_RADIUS):
    alpha = arr256[:, :, 3]
    alpha_img = Image.fromarray(alpha, mode='L')
    blurred = alpha_img.filter(ImageFilter.GaussianBlur(radius=feather))
    return np.array(blurred, dtype=np.uint8)


def render_frame(region_map, alpha_orig_uint8, alpha_feathered, colors):
    h, w = region_map.shape
    frame = np.zeros((h, w, 4), dtype=np.uint8)

    has_region = region_map >= 0
    alpha_final = np.where(has_region,
                           np.maximum(alpha_orig_uint8, alpha_feathered), 0)
    frame[:, :, 3] = alpha_final

    for k in range(5):
        mask = region_map == k
        for c in range(3):
            frame[:, :, c][mask] = colors[k, c]

    return Image.fromarray(frame, mode='RGBA')


def process_image(input_path, output_dir):
    filename = os.path.basename(input_path)
    name_no_ext = os.path.splitext(filename)[0]
    base_name = name_no_ext.replace('ICON', '', 1).replace('_128', '').strip()

    print(f"\n{'='*50}")
    print(f"Processing: {filename}")

    T = 10.0
    n_frames = 140

    img = Image.open(input_path).convert('RGBA')
    arr256 = np.array(img)

    print("Building region map by color matching...")
    region_map, alpha_orig = build_region_map_by_color(arr256)
    alpha_orig_uint8 = (alpha_orig * 255).astype(np.uint8)

    for k in range(5):
        count = np.sum(region_map == k)
        if count > 0:
            ys, xs = np.where(region_map == k)
            cx, cy = xs.mean(), ys.mean()
            print(f"  Region {k}: {count} pixels, center=({cx:.0f},{cy:.0f})")

    print("Creating feathered alpha edge...")
    alpha_feathered = build_feathered_alpha(arr256)

    frames = []
    print(f"Generating {n_frames} frames (T={T}s)...")
    for i in range(n_frames):
        t = i * T / n_frames
        colors = compute_colors(t, T)
        frame = render_frame(region_map, alpha_orig_uint8, alpha_feathered,
                             colors)
        frames.append(frame)
        if (i + 1) % 35 == 0:
            print(f"  Frame {i+1}/{n_frames} done")

    frames_dir = os.path.join(output_dir, f'frames_block')
    os.makedirs(frames_dir, exist_ok=True)
    print(f"Saving individual frames to: {frames_dir}")
    for i, f in enumerate(frames):
        f.save(os.path.join(frames_dir, f'{base_name}_frame_{i:04d}.png'))

    gif_path = os.path.join(output_dir, f'Logo-{base_name}_block.gif')
    print(f"Saving GIF: {gif_path}")
    duration_ms = int(T * 1000 / n_frames)

    pil_frames = []
    for f in frames:
        rgba = f.convert('RGBA')
        arr_f = np.array(rgba)
        alpha = arr_f[:, :, 3]
        transparent_mask = alpha < 128
        arr_f[:, :, 3] = np.where(transparent_mask, 0, 255)
        processed = Image.fromarray(arr_f, mode='RGBA')
        pil_frames.append(processed)

    first_frame = pil_frames[0]
    first_frame.save(
        gif_path,
        save_all=True,
        append_images=pil_frames[1:],
        duration=duration_ms,
        loop=0,
        disposal=2,
        optimize=True,
        transparency=0,
    )

    gif_size_kb = os.path.getsize(gif_path) / 1024
    print(f"GIF saved: {gif_size_kb:.1f} KB, {duration_ms}ms/frame")

    return gif_path


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))

    pattern = os.path.join(script_dir, 'ICON*_128.png')
    input_files = sorted(glob.glob(pattern))

    print(f"Found {len(input_files)} icon files:")
    for f in input_files:
        print(f"  - {os.path.basename(f)}")

    if not input_files:
        print("No ICON*_128.png files found!")
        return

    results = []
    for input_path in input_files:
        try:
            result = process_image(input_path, script_dir)
            results.append(result)
        except Exception as e:
            print(f"ERROR processing {os.path.basename(input_path)}: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'='*50}")
    print(f"Done! Generated {len(results)} GIF files:")
    for r in results:
        print(f"  - {os.path.basename(r)}")


if __name__ == '__main__':
    main()
