# Local model assets

The original Beta 1.0 build uses `src/chair.o3d` and `src/b65_palette_1.bmp`. Their upstream provenance and redistribution permissions have not been established during packaging. They are therefore intentionally excluded from the repository upload folder. A complete build needs the matching files, and the executable embeds them. The maintainer must verify permission to use and redistribute both before adding them to a public repository or distributing compiled binaries. If permission is unavailable, replace them with original or suitably licensed resources and adapt and retest wheel splitting as needed. Do not assume the project license covers third-party assets.

The aXYZ humans, vehicle files and locally converted resources are not included in the source repository. Players supply their legally installed game resources locally. See `src/NOTICE.txt`.
