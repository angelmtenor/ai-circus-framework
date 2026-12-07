# 00 — Your development environment - Behind a corporate proxy

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

Skip this section at home. Many company networks send all traffic through a **proxy**, and some
proxies also **inspect HTTPS**: they open the encrypted traffic and sign it again with the company's
own root certificate (a **CA**). Your browser trusts that CA because IT installed it on Windows or
macOS. Linux, WSL and containers do not know it, so tools fail with `certificate verify failed` or
`self-signed certificate in certificate chain`.

The fix always has two parts: tell each tool **where the proxy is**, and make it **trust the
company CA**. Never switch verification off (`--insecure`, `verify=False`,
`NODE_TLS_REJECT_UNAUTHORIZED=0`): that also lets anyone in the middle read your traffic and your keys.

### 1. Get the proxy address and the root CA

Ask IT for both: the proxy URL (for example `http://proxy.example.com:8080`) and the root CA as a
PEM file, a text file that starts with `-----BEGIN CERTIFICATE-----`. On Windows you can export it
yourself: run `certmgr.msc` → *Trusted Root Certification Authorities* → *Certificates* → right-click
the company's root → *All Tasks* → *Export* → *Base-64 encoded X.509 (.CER)*. Copy the file into
Linux as `company-root-ca.crt` (from WSL, your Windows disk is under `/mnt/c`).

### 2. Linux and WSL

Add the CA to the system's list, which `git`, `curl` and `apt` use:

```bash
sudo cp company-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates        # prints "1 added"
```

Then add these lines to `~/.bashrc` and open a new terminal:

```bash
export HTTP_PROXY=http://proxy.example.com:8080
export HTTPS_PROXY=$HTTP_PROXY
export NO_PROXY=localhost,127.0.0.1,::1,.localhost   # later modules use *.localhost addresses
export http_proxy=$HTTP_PROXY https_proxy=$HTTPS_PROXY no_proxy=$NO_PROXY   # some tools read only lower case
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt   # Python and uv
export REQUESTS_CA_BUNDLE=$SSL_CERT_FILE                   # the requests library
export NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/company-root-ca.crt   # Node.js and Claude Code
```

`apt` (used by `setup_sudo.sh`) runs as root and reads its own setting:

```bash
echo 'Acquire::http::Proxy "http://proxy.example.com:8080"; Acquire::https::Proxy "http://proxy.example.com:8080";' \
  | sudo tee /etc/apt/apt.conf.d/95proxy
```

**On WSL:** with Windows 11's mirrored networking (the course's
[wslconfig.example](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/windows/wslconfig.example) turns it on), WSL can copy the proxy from Windows'
settings (`autoProxy`, on by default). Run `env | grep -i proxy` before setting it by hand. WSL
never copies certificates: step 2's `update-ca-certificates` is always needed.

### 3. Docker: the engine and your containers

The Docker engine downloads images itself, so it needs the proxy too:

```bash
sudo mkdir -p /etc/systemd/system/docker.service.d
printf '[Service]\nEnvironment="HTTPS_PROXY=http://proxy.example.com:8080" "NO_PROXY=localhost,127.0.0.1"\n' \
  | sudo tee /etc/systemd/system/docker.service.d/http-proxy.conf
sudo systemctl daemon-reload && sudo systemctl restart docker
```

After the restart it also trusts the CA you added in step 2.

Containers are separate machines: they get neither your proxy nor your CA. For the proxy, put it
in `~/.docker/config.json`, and Docker passes it to every build and every container:

```json
{
  "proxies": {
    "default": {
      "httpProxy": "http://proxy.example.com:8080",
      "httpsProxy": "http://proxy.example.com:8080",
      "noProxy": "localhost,127.0.0.1,.localhost"
    }
  }
}
```

For the CA, never copy it into an image you share: the image would only work inside your company.
Give it to the container from outside instead.
