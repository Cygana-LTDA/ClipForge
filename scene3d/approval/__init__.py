"""The user's approval of the Cenário 3D previews: `clipforge.scene3d-approval` v1
(docs/index.html#cenario-3d-aprovacao).

- contract.py  the file format and its validator (closed schema, nothing repaired);
- hashes.py    the current hashes of each take (what an approval binds);
- gate.py      the delivery gate: N7 refuses to run unless the whole piece was approved at N6
               with the same hashes;
- __main__.py  `python -m scene3d.approval record|status`: record an approval from the user's
               literal phrase (only when the user really approved), and show what still holds.

Approving never authorizes publication (AGENTS.md); the file says so in a field that can only be
false.
"""
