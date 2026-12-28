class Tplr < Formula
  desc "Manage GPU rentals and deployments on Templar"
  homepage "https://tplr.ai/"
  license "MIT"

  release = "0.38.0"

  on_macos do
    on_arm do
      url "https://github.com/templar-labs/basilica/releases/download/basilica-cli-v#{release}/tplr-#{release}-aarch64-apple-darwin.tar.gz"
      sha256 "f6b9ef83a9888f937e31d586dedddb39432843064ceff769c16a845433bc95ba"
    end
    on_intel do
      url "https://github.com/templar-labs/basilica/releases/download/basilica-cli-v#{release}/tplr-#{release}-x86_64-apple-darwin.tar.gz"
      sha256 "f3a537121256cb69c46c5b248f9645b70770c5483029ebaafdc9b6cc3efdbe89"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/templar-labs/basilica/releases/download/basilica-cli-v#{release}/tplr-#{release}-aarch64-unknown-linux-musl.tar.gz"
      sha256 "da311e07ab11e4e1c74bcc985f87882f53c092f887a2ceec049dd572255d8580"
    end
    on_intel do
      url "https://github.com/templar-labs/basilica/releases/download/basilica-cli-v#{release}/tplr-#{release}-x86_64-unknown-linux-musl.tar.gz"
      sha256 "6af6c314787bf6f1d98518c14ffc990994dabc7899664d1461195b24345566cb"
    end
  end

  def install
    bin.install "tplr"
  end

  test do
    assert_equal "tplr #{version}", shell_output("#{bin}/tplr --version").strip
    assert_match "tplr ls", shell_output("#{bin}/tplr --help")
  end
end
