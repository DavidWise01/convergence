# CONVERGENCE-027 — Original certificate archive recovery

**HJC-125 JOINT KERNEL: HOLD — original matrices not recovered.**

Recovery scope checked on 2026-12-10:
- The DavidWise01/toph-cortex default branch contains HJC-125 through HJC-133 reports, but not the original HJC-132 frozen ZIP bytes or six HJC-125 projection matrices.
- Its GitHub releases list is empty. Its Actions artifacts include one unrelated Fiddler artifact only.
- Connected Library content/title search for HJC-132/HJC-125 certificate ZIP found no original archive. Later HJC PDFs are not a substitute.
- The HJC-132 source narrative records archived ZIP SHA256 c0865896f911a4b6595de24d022df0ab0d9473f7e8c949237c132d8964c032bc and manifest SHA256 fca15a586985e9ea7313a460cc8e2fb68906fb82a3de82f44aa8239cb4c3555c. These are narrative historical pins, not a replacement for physical source bytes.

Run the intake tool when archive bytes become available:
```sh
python research/shadows027/intake027.py path/to/HJC132-original.zip
```

The script fails closed on absent, changed, duplicate, unsafe or malformed archive data, and inventories digests of validated ZIP members. It does not automatically assert that the original projections were recovered. Only after archive authentication and original matrix extraction should CONVERGENCE-026 calculate exact rank.

Eight synthetic ZIP test fixtures exercise the recovery gate. The tests do not claim to authenticate HJC-132 archive material.

Sources:
- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-132-PORTABLE-CERTIFICATE-FREEZE.md
- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-125-COMMON-PROJECTION-GEOMETRY.md

**Boundary: original artifact bytes HOLD, original HJC-125 joint reconstruction HOLD.**
