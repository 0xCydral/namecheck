# A live recording of the real tool. Run from the repo root:  vhs docs/demo.tape
# It makes docs/assets/demo.gif and docs/assets/demo-poster.png.
Output docs/assets/demo.gif

Set Shell "bash"
Set Theme "Catppuccin Mocha"
Set FontSize 16
Set Width 1200
Set Height 1480
Set Padding 24
Set TypingSpeed 55ms
Set Framerate 20
Set LoopOffset 0

# `namecheck` resolves to the source-tree entry point; the viewer never sees this block.
# The raw recording holds the full network wait; docs/cut_demo.sh trims it afterwards.
Hide
Type "export PS1='\[\e[2m\]~/namecheck\[\e[0m\] \[\e[32m\]❯\[\e[0m\] '" Enter
Type "alias namecheck='python3 ./namecheck'" Enter
Type "clear" Enter
Show

Sleep 800ms
Type "namecheck notion fernwick gemvari"
Sleep 600ms
Enter

# The checks hit live registries; give them time. The run is over when the prompt returns.
Wait@300s /namecheck ❯$/
Sleep 4s
Screenshot docs/assets/demo-poster.png
Sleep 500ms
