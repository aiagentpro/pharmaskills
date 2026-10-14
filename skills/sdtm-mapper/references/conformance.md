# Reading conformance reports

`validation_report.json` names the engine. `cdisc-core` means a CDISC CORE executable ran.
`pharmaskills-native` means the built-in structural and terminology checks ran; they are not
CDISC CORE rules, so say so in every summary.

Native rule groups: PSK-0001 to PSK-0004 variable presence and non-standard variables; PSK-0005
and PSK-0021 controlled terminology; PSK-0006 to PSK-0008 keys and sequence numbers;
PSK-0009, PSK-0011, PSK-0012 dates and study days; PSK-0010, PSK-0014, PSK-0019 XPT limits;
PSK-0015 supplemental qualifiers; PSK-0013, PSK-0016 to PSK-0018, PSK-0020 consistency.

Build issues (B-codes): B001 value without a mapping, B003 date left blank, B007 unit
conversion failed, B012 study day without RFSTDTC. Fix the spec, not the data.
