#pragma once

#include <cstddef>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <string_view>

class FSocket;

namespace sim {

// The connection to the Python process that drives the simulator.
//
// Python sends one command per line of text. The simulator answers each with a line, and
// after a "frame" line with the image bytes. See Commands in SimCamera.cpp.
class Link {
 public:
  // Connects to a listening Python process. Null if nothing is listening.
  static std::unique_ptr<Link> Connect(const std::string& host, int port);

  ~Link();
  Link(const Link&) = delete;
  Link& operator=(const Link&) = delete;

  // The next whole line Python has sent, if one has arrived. Never waits.
  std::optional<std::string> PollLine();

  bool Send(std::string_view text);
  bool Send(std::span<const std::byte> bytes);

  // True once Python has hung up.
  bool closed() const { return closed_; }

 private:
  struct Close {
    void operator()(FSocket* socket) const;
  };

  explicit Link(FSocket* socket);

  std::unique_ptr<FSocket, Close> socket_;
  std::string received_;
  bool closed_ = false;
};

}  // namespace sim
