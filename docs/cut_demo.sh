#!/usr/bin/env sh
# Cut the long network wait out of the raw vhs recording, like asciinema's --idle-time-limit.
#   vhs docs/demo.tape && sh docs/cut_demo.sh <seconds where the result appears>
# Keeps the first 7 s (command and progress bars), then everything from 1 s before the result,
# and holds the final frame 5 s. The progress timer on screen shows how long the wait really was.
set -eu
cd "$(dirname "$0")/assets"
at=${1:?usage: cut_demo.sh <seconds where the result appears>}
start=$(awk "BEGIN{print $at - 1}")
ffmpeg -v error -y -i demo.gif -filter_complex "
  [0:v]trim=0:7,setpts=PTS-STARTPTS[a];
  [0:v]trim=start=$start,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=5[b];
  [a][b]concat=n=2:v=1,split[x][y];
  [x]palettegen=max_colors=128[p];
  [y][p]paletteuse=dither=none" demo.cut.gif
mv demo.cut.gif demo.gif
