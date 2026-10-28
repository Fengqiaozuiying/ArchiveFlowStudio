from PIL import Image
import os
import glob

TARGET_SIZE = 128


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))

    pattern = os.path.join(script_dir, 'Logo*.png')
    input_files = sorted(glob.glob(pattern))

    print(f"Found {len(input_files)} source files:")
    for f in input_files:
        print(f"  - {os.path.basename(f)}")

    if not input_files:
        print("No Logo*.png files found!")
        return

    results = []
    for input_path in input_files:
        filename = os.path.basename(input_path)
        name_no_ext = os.path.splitext(filename)[0]

        icon_name = name_no_ext.replace('Logo', 'ICON', 1).strip()
        output_name = f"{icon_name}_{TARGET_SIZE}.png"
        output_path = os.path.join(script_dir, output_name)

        print(f"\n{filename}  ->  {output_name}")

        img = Image.open(input_path).convert('RGBA')
        print(f"  Original: {img.size}")

        img_resized = img.resize((TARGET_SIZE, TARGET_SIZE), Image.LANCZOS)
        print(f"  Resized:  {img_resized.size}")

        img_resized.save(output_path)
        print(f"  Saved:    {output_name}")
        results.append(output_path)

    print(f"\nDone! Generated {len(results)} files:")
    for r in results:
        print(f"  - {os.path.basename(r)}")


if __name__ == '__main__':
    main()
