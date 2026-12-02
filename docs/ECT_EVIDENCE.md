# ECT evidence register
Source observation CONFIRMED does not mean target hardware verified. Prior web text observations with incomplete image/full-text access are leads where noted. Mirrors do not count as independent sources.

| ID | Source locator | Scope / limitation |
|---|---|---|
| E01 | https://ozvolvo.org/archive/?book=908864f399 printed pp22/34; existing LH24_CONNECTOR_REFERENCE.md | 1994 B230FB/AUTO sender routes; edition/market and physical harness unverified. LH page hash d48a426342a54fb6103f1ed2eaf9b9e27314d196df91b134d3459411075fc8a2 |
| E02 | Mitchell 1994 940 wiring PDF pp14–15; existing data/sensor_reference.json | Dual routes; SHA256 598b13c57db63f102cd020d355f463bc913a8ffdd297564a06fbd98d594002c1 |
| E03 | https://sergvolvo.com/spravochnic/PDBC/789.pdf printed pp34–35 Group23, pp98–99 Group38; TP30518/10 Group23 | Historical resistance points, conflicting low-temperature limits, gauge profiles unresolved. Prior text review, image audit incomplete. |
| E04 | https://www.240.se/litteratur/tp32134.pdf printed pp2–3/PDF4–5, pp59–61/PDF61–63 EE2–EE7, p178/PDF180 | Historical 240 voltage envelopes, disconnected reference, isolated resistance test, unstable LH voltage from MY92. Local scan SHA256 50dc6a4c7252839cea6616069361975aeda96ba9e744fdef25802cd4cd379bfa. Images previously inspected. Not target calibration. |
| E05 | https://www.uploadarchief.net/files/download/bosch%20sensors_temperature.pdf ; https://www.bosch-motorsport.de/products/sensors/temperature/temperature-sensor-ntc-m12/ | Curve A family; dual 032 vs single 026; not equal tolerances. |
| E06 | TP32053/1 printed p27 EH; 1995 940 B230FT ED/FF; TP32134/1 EE | Historical VST and DTC procedures. High-voltage VST message not universal ECU threshold. Exact target logic unknown. |
| E07 | https://www.240.se/litteratur/sm23-211.pdf p3 (1990-06); https://www.240.se/litteratur/sm28-209.pdf p1 (1993-08) | Monitor average, ground warning, adapter filtering. ECT-specific response missing; image audit incomplete. |
| E08 | https://github.com/redblockpowered/lh-jetronic/tree/18cd59919784a22df038236d8d6df50f1b328944 ; hardware/lh2.4_hybrid.txt line453; ipdown PDFs; https://www.keil.com/dd/docs/datashts/infineon/80x515_um.pdf | Static evidence. AD_IN3 appears under LH2.3 notes; not 935 physical mapping. Exact target MCU unknown. |
| E09 | https://www.volvo850.ru/progPC/VST.pdf A0909012-1 | Autodiagnos function tables; B230FB listed, no LH2.4/EZ116K live serial monitor established. No proof of universal absence. |
| E10 | Volvo Group38 catalog, FAE32400/32390, 1992 940 gauge test tool 9995824-1 | Sender/cluster identity unresolved, catalog leads only where exact edition/page missing. Test resistor not sensor curve. |
| E11 | https://github.com/paperweightfactory/Volvo_B230FT_sensors_and_actuators_for_use_with_a_stand-alone_ECU README blob 05d5028b219990051dcd81345456a1abb56def9a | Dual NTC/routing, cites TP0302057; not independently measured curve. |
| E12 | https://www.240turbo.com/volvo240mods.html ; https://www.volvoclub.org.uk/faq/EngineSensors.html ; https://turbobricks.com/threads/high-idle-after-highway-run-lh2-4.362939/ | Field reports, not calibration. |
| E13 | https://www.etanol.nu/forum/viewtopic.php?f=7&t=6526 ; https://etanol.nu/forum/viewtopic.php?f=7&t=3721&view=print ; https://volvoforums.com/forum/volvo-240-740-940-12/b230fb-coolant-temperature-sensor-113220/ | Anecdotal measurements, other variants/installations, incomplete full-text access. |

No original manuals, raw ROMs or proprietary extracted tables reproduced. Reopen unverified sources before promotion. Preserve local R6 privately.
