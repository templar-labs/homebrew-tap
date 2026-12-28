class Tplr < Formula
  desc "Manage GPU rentals and deployments on Templar"
  homepage "https://tplr.ai/"
  license "MIT"

  release = "0.38.3"

  on_macos do
    on_arm do
      url "https://github.com/templar-labs/basilica/releases/download/basilica-cli-v#{release}/tplr-#{release}-aarch64-apple-darwin.tar.gz"
      sha256 "d743bcfc7c151967f59e0465d0749c9a10e3fe540630ed2b2c67ed8fd4dc59bf"
    end
    on_intel do
      url "https://github.com/templar-labs/basilica/releases/download/basilica-cli-v#{release}/tplr-#{release}-x86_64-apple-darwin.tar.gz"
      sha256 "10189c0c810a199a24e675fd8f5eab2e95e1aac32d57fb0d49855c4f6402878a"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/templar-labs/basilica/releases/download/basilica-cli-v#{release}/tplr-#{release}-aarch64-unknown-linux-musl.tar.gz"
      sha256 "ee4d1be33934268c4d081a38efd27d729ba17df4973c274b1dee2af7e261ceb1"
    end
    on_intel do
      url "https://github.com/templar-labs/basilica/releases/download/basilica-cli-v#{release}/tplr-#{release}-x86_64-unknown-linux-musl.tar.gz"
      sha256 "9dd2e154d84ffa0b5bbcdf3e2e87c1ce8066c40a17045ed6c89af0b0141a750f"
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
