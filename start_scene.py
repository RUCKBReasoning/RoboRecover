"""Save the camera view at policy handoff for one RoboRecover scenario."""
import argparse
from pathlib import Path

from roborecover import load
from roborecover.loader import ROOT


def main():
    from PIL import Image

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, choices=["libero", "robotwin"])
    parser.add_argument("--mode", choices=["replay", "snapshot"], default="replay")
    parser.add_argument(
        "--index", type=int, required=True, help="Scenario index (0-199)"
    )
    parser.add_argument("--scenarios", type=Path, default=ROOT / "scenarios")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    env, obs, instruction = load(args.platform, args.index, args.scenarios, args.mode)
    try:
        print(args.platform, args.index, args.mode, instruction)
        image = (
            obs["agentview_image"][::-1, ::-1]
            if args.platform == "libero"
            else obs["observation"]["head_camera"]["rgb"]
        )
        Image.fromarray(image).save(out)
    finally:
        env.close() if args.platform == "libero" else env.close_env()


if __name__ == "__main__":
    main()
