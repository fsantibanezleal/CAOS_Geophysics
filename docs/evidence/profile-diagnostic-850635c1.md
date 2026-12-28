# Protected profile diagnostic qualification

Candidate `850635c19cd3bd08dab1d936887e296e92cc40c8` passed the isolated
host run. Receipt `/var/lib/geophysics-deploy/profile-diagnostic-850635c1/qualification.json`
has SHA-256 `2d04ee5e1d5820730c7042ab6e11c42e05b36fb9cdd5f5274fd59c2428e0f9f8`.
Both jobs reported no failure, proved extinction and completed their guardians.
The driver checked numerical verdicts, original bytes, bundle round trips and
owner isolation. Production was not activated.

| Method | Wall seconds | Result SHA-256 |
| --- | ---: | --- |
| ERT topographic profile | 171.67 | `c6eb961da102ef7f410357df87eef3f572c25e1d9408353426dcb12258c0bf20` |
| Traveltime first-arrival profile | 285.30 | `fb5ee4d2323e1cf9ec71029ee6ff331b30edbae4ddd949be4b632a9c9eff15c0` |

The previous diagnostic receipt `f4af5b1b53644d711542bf54c723d402476a728dcb9755ca32004ec49637438c`
failed before launch. A bounded guardian probe located `manager_library_changed`.
The installed systemd library was verified against the local package database
and its current digest pinned in the new isolated configuration. Earlier
configuration, sudoers and failed custody were preserved. This is host
qualification evidence for the named candidate, not production acceptance.
