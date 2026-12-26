Kids Screen Time Controller v2 preview
=====================================
Read README.md for installation, update, testing and rollback instructions.

Existing v1.2.2 installations: cancel the old timer, back up C:\Scripts, copy
all v2 files into the same folder, run setup.bat, restart Windows, then reload
the extension (2.0.0) and refresh YouTube tabs.
Existing v2 (alias-only update): back up and replace controller.py; no restart
or extension reload is required. Run kids help to confirm.

SHORT COMMAND                 FULL COMMAND
kids                          kids start
kids 20                       kids start 20
kids 20 no                    kids start 20 noswitch
kids 30 2                     kids start 30 2
kids s                        kids status
kids c                        kids cancel
kids +10 / kids e 10          kids extend 10
kids -5 / kids r 5            kids reduce 5
kids h                        kids hibernate
kids lg                       kids log / kids history
kids l 60 / kids l off        kids limit 60 / kids limit off
kids v en / kn / off          kids voice en / kn / off
kids w on / off               kids warnings on / off
kids p s / kids p off         kids pin set / kids pin off
kids a ls                     kids allow list
kids a add example.com        kids allow add example.com
kids a rm example.com         kids allow remove example.com
kids a on / off               kids allow on / off
kids d pw                     kids dashboard password
kids d                        kids dashboard start
kids d x                      kids dashboard stop
kids t                        kids tray
kids b x                      kids bridge stop
kids ?                        kids help

All short and full commands are equivalent. See README.md or kids help for
details, including no-switch variants and mixed short/full subcommands.
See README.md before enabling remote access or website allowlisting.
Test on your Windows PC before relying on preview behavior.
