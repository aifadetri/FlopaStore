# WiFi Lab NX

WiFi Lab NX 1.1.0 provides adapter diagnostics, live charts and offline protocol summaries for flopaNX 0.13 and 0.14 with FlipCTL 24. The 256 × 144 panel uses the FlipCTL Python runtime and Slint.

## Try it on Switch

1. Connect the console to the internet. Open **FlopaStore 0.3.0 → Browse → Switch only → WiFi Lab NX**. Review the package and confirm installation with **A**. If the store marks an earlier manual copy as **Local**, move that copy out of Apps first.
2. Launch **Apps → Network → WiFi Lab NX**. Use **Left / Right** to change tabs and **B** to go back. Hardware identification and counters work offline.
3. For the full set of measurements, connect to Wi-Fi. In **Tools**, press **A** to review setup and **A** again to install. **B** cancels the download. With the tested Debian 13 ARM64 image this uses about 34 MB of downloads. Allow 300 MiB of free space during setup.
4. Send a trusted `.pcap` or `.pcapng` to the flopaDrop **Inbox** as a normal file. Open **Files**, select it with **Up / Down**, then press **A**. Files can also go in Downloads or Documents, directly or under the flopaDrop subfolder.

## Read the panel

- **Link** displays the last 28 signal samples, band, channel, frequency and negotiated transmit rate. The signal graph covers −100 to −30 dBm. The active radio is selected automatically. Use **Up / Down** to switch if multiple adapters exist.
- **Traffic** shows bytes per second from the local Wi-Fi interface counters. Each graph scales independently. **A** freezes or resumes the charts. Link speed and actual throughput can differ.
- **Files** counts TCP, UDP, ICMP and other frames locally. TShark reads up to 10,000 frames per file. The file size limit is 16 MiB. No frame payloads, addresses or credentials are displayed. No live packet capture.
- **Hardware** opens a snapshot for the adapter selected in Link. Use **Up / Down** to change pages. Press **A** to save the complete report under `~/Documents/wifi-*.txt`. Reopen the tab to refresh.
- **Tools** checks for iw and TShark. If a driver omits a reading, it appears as a dash. Before setup, the panel uses Linux traffic counters and any signal reading exported by the kernel.

Setup uses apt to verify the Debian 13 and Debian security indexes and download the packages. The app extracts them with dpkg-deb under `~/.local/share/wifi-lab-nx/current` without executing package installation scripts. It does not change the root filesystem. Run setup again to refresh the private tools. Only use files you trust and keep TShark up to date.

## Hardware Diagnostics

Linux supplies the device ID, driver, firmware string, kernel, architecture, link state and RX/TX counters. A PCI family label is a hint from the bus ID. Revisions may share an ID. The app does not infer a chip from the console model.

Install **Tools** if the **Capabilities** page asks for iw. **Reported modes** shows the driver's advertised interface types. **Yes** means listed, **Not listed** means absent from a returned list, and **Unknown** means the information was unavailable. The app never changes radio modes or tests them. Channel counts show enabled entries versus all entries in each reported band. Local restrictions can still apply.

The text report stays on the console. It omits network names, MAC addresses, IP addresses and file contents. A virtual adapter in a test screenshot can report different capabilities from the built-in Switch radio.
