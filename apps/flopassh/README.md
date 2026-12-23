# flopaSSH 1.0.0

Open a temporary OpenSSH shell or transfer files over SFTP on your own Switch. This app requires [flopaNX 0.16](https://github.com/aifadetri/flopaNX/releases/tag/v0.16) and FlipCTL 24. Install it in **FlopaStore → Browse → Switch only**. Start it from **Apps → Network**.

## Connect from a Mac or Linux laptop

1. Connect both devices to the same trusted Wi-Fi. On your computer, use an existing Ed25519 SSH key. If you have none, run `ssh-keygen -t ed25519`, choose an unused filename and set a passphrase. Keep the private key on your computer.
2. Run `ssh-keygen -lf ~/.ssh/id_ed25519.pub` to see the laptop fingerprint. Adjust the path if you chose a different filename. In flopaDrop, send **only the public .pub file** to **Inbox** as a normal file. In the Mac file picker, press **Command + Shift + G** and enter `~/.ssh/`. Close flopaDrop.
3. Open flopaSSH. **Left / Right** change tabs. On **Key**, use **Up / Down** to choose a file and **A** to reload. On **Setup**, use **Up / Down** for 15, 30 or 60 minutes and **A** for port 2222, 2223 or 8022. The defaults are 15 minutes and port 2222.
4. On **Server**, press **A**. Compare the entire laptop fingerprint with the one from step 2. Press **X** on the Switch or tap **Allow access** only on a match. **B** denies the request.
5. The Server tab shows your connection command. Press **Right** and **A** to see a QR code and the Switch host fingerprint. Use the actual IP and port shown by your Switch. For example, run `ssh -p 2222 flopa@192.168.1.40` for a shell or `sftp -P 2222 flopa@192.168.1.40` for file transfer. With a custom key, add `-i ~/.ssh/your_key` before the username. Compare the fingerprint shown on your computer with both lines on the Switch before accepting. A QR code contains the SSH address only. The client still needs the matching private key.
6. Press **B** in the app to leave it running. View connections under **Clients**, including pending logins. To close the listener and current connections, press **A** twice on **Server**, or tap **SSH ON** in the **+** menu and choose **Stop SSH**.

## Access and limits

Approval gives the key holder full shell and file access as the Ubuntu user `flopa`. Only approve your own key. Admin setup and the sudo password are independent of SSH. No password logins, root SSH login or SSH forwarding. Run only trusted software in this session.

The listener binds to a private Wi-Fi IPv4 address and accepts up to four connections from the same subnet. It stops on timeout or loss of the selected address. Client isolation on a guest network can prevent connections. New sessions require approval again. No internet relay or automatic startup.

The app reads regular Ed25519 .pub files from Downloads and Documents, including their flopaDrop folders. It sends one public key to a local flopaNX socket. The host stores its own SSH identity under `~/.local/share/flopanx-ssh`. The app never asks for your private key or sudo password.
