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

WAVE_ANGLE_DEG = 30.0
N_COLORS = 5


def build_projection_map(h, w, angle_deg):
    theta = np.deg2rad(angle_deg)
    dir_x = np.cos(theta)
    dir_y = np.sin(theta)
    y_coords, x_coords = np.mgrid[0:h, 0:w]
    proj = x_coords * dir_x + y_coords * dir_y
    return proj, dir_x, dir_y


def compute_flow_colors(proj, t, T, n_colors=N_COLORS):
    p_min = proj.min()
    p_max = proj.max()
    p_range = p_max - p_min
    p_norm = (proj - p_min) / p_range * n_colors
    time_offset = -(t / T) * n_colors
    pos = (p_norm + time_offset) % n_colors
    k = np.floor(pos).astype(np.int32) % n_colors
    frac = pos - np.floor(pos)
    w_prev = np.cos(np.pi / 2 * frac)**2
    w_curr = np.sin(np.pi / 2 * frac)**2
    colors = np.zeros((*proj.shape, 3), dtype=np.float64)
    for c in range(3):
        colors[:, :, c] = (BASE_COLORS[k, c] * w_prev +
                           BASE_COLORS[(k + 1) % n_colors, c] * w_curr)
    return np.clip(colors, 0, 255).astype(np.uint8)


def render_flow_frame(colors_uint8, alpha_orig_uint8):
    h, w = colors_uint8.shape[:2]
    frame = np.zeros((h, w, 4), dtype=np.uint8)
    frame[:, :, :3] = colors_uint8
    frame[:, :, 3] = np.where(alpha_orig_uint8 > 30, alpha_orig_uint8, 0)
    return Image.fromarray(frame, mode='RGBA')


def build_feathered_alpha(arr256, feather=FEATHER_RADIUS):
    alpha = arr256[:, :, 3]
    alpha_img = Image.fromarray(alpha, mode='L')
    blurred = alpha_img.filter(ImageFilter.GaussianBlur(radius=feather))
    return np.array(blurred, dtype=np.uint8)


def process_image(input_path, output_dir):
    filename = os.path.basename(input_path)
    name_no_ext = os.path.splitext(filename)[0]

    print(f"\n{'='*50}")
    print(f"Processing: {filename}")

    T = 10.0
    n_frames = 140

    img = Image.open(input_path).convert('RGBA')
    arr = np.array(img)
    h, w = arr.shape[:2]

    print(f"Image size: {w}x{h}")

    proj, dir_x, dir_y = build_projection_map(h, w, WAVE_ANGLE_DEG)
    print(f"Wave direction ({WAVE_ANGLE_DEG} deg): ({dir_x:.4f}, {dir_y:.4f})")
    print(f"Projection range: [{proj.min():.2f}, {proj.max():.2f}]")

    alpha_orig_uint8 = arr[:, :, 3]

    frames = []
    print(f"Generating {n_frames} frames (T={T}s)...")
    for i in range(n_frames):
        t = i * T / n_frames
        colors = compute_flow_colors(proj, t, T)
        frame = render_flow_frame(colors, alpha_orig_uint8)
        frames.append(frame)
        if (i + 1) % 35 == 0:
            print(f"  Frame {i+1}/{n_frames} done")

    base_name2 = name_no_ext.replace('ICON', '', 1).replace('_128', '').strip()
    gif_name = f"Logo-{base_name2}_flow.gif"
    gif_path = os.path.join(output_dir, gif_name)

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

    merged = Image.new(
        'RGBA', (pil_frames[0].width, pil_frames[0].height * len(pil_frames)))
    for i, f in enumerate(pil_frames):
        merged.paste(f, (0, i * f.height))

    merged_rgb = merged.convert('RGB')
    quantized_merged = merged_rgb.quantize(colors=255,
                                           method=Image.Quantize.FASTOCTREE,
                                           dither=Image.Dither.NONE)
    palette_list = quantized_merged.getpalette()[:765] + [0, 0, 0]
    palette_list = palette_list[:768]
    quantized_merged.putpalette(palette_list)

    TRANSPARENT_IDX = 255

    p_frames = []
    for f in pil_frames:
        f_rgb = f.convert('RGB')
        p = f_rgb.quantize(palette=quantized_merged,
                           method=Image.Quantize.FASTOCTREE,
                           dither=Image.Dither.FLOYDSTEINBERG)
        arr_p = np.array(p)
        a = np.array(f)[:, :, 3]
        arr_p[a < 128] = TRANSPARENT_IDX
        p = Image.fromarray(arr_p, mode='P')
        p.putpalette(palette_list)
        p_frames.append(p)

    p_frames[0].save(
        gif_path,
        save_all=True,
        append_images=p_frames[1:],
        duration=duration_ms,
        loop=0,
        disposal=2,
        optimize=True,
        palette=palette_list,
        transparency=TRANSPARENT_IDX,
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
