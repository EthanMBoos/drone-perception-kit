#include "Link.h"

#include <array>

#include "Common/TcpSocketBuilder.h"
#include "Interfaces/IPv4/IPv4Address.h"
#include "Interfaces/IPv4/IPv4Endpoint.h"
#include "SocketSubsystem.h"
#include "Sockets.h"

namespace sim {

void Link::Close::operator()(FSocket* socket) const {
  socket->Close();
  ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->DestroySocket(socket);
}

Link::Link(FSocket* socket) : socket_(socket) {}

Link::~Link() = default;

std::unique_ptr<Link> Link::Connect(const std::string& host, int port) {
  FIPv4Address address;
  if (!FIPv4Address::Parse(UTF8_TO_TCHAR(host.c_str()), address)) {
    return nullptr;
  }
  FSocket* socket =
      FTcpSocketBuilder(TEXT("PerceptionSim")).AsBlocking().WithSendBufferSize(4 << 20).Build();
  if (socket == nullptr) {
    return nullptr;
  }
  std::unique_ptr<Link> link(new Link(socket));
  if (!socket->Connect(*FIPv4Endpoint(address, port).ToInternetAddr())) {
    return nullptr;
  }
  return link;
}

std::optional<std::string> Link::PollLine() {
  // A socket that is readable with nothing to read has been closed by the other side.
  while (!closed_ && socket_->Wait(ESocketWaitConditions::WaitForRead, FTimespan::Zero())) {
    uint32 waiting = 0;
    std::array<char, 4096> chunk;
    int32 count = 0;
    if (!socket_->HasPendingData(waiting) ||
        !socket_->Recv(reinterpret_cast<uint8*>(chunk.data()), chunk.size(), count) || count <= 0) {
      closed_ = true;
      break;
    }
    received_.append(chunk.data(), count);
  }
  const std::size_t end = received_.find('\n');
  if (end == std::string::npos) {
    return std::nullopt;
  }
  std::string line = received_.substr(0, end);
  received_.erase(0, end + 1);
  return line;
}

bool Link::Send(std::string_view text) { return Send(std::as_bytes(std::span(text))); }

bool Link::Send(std::span<const std::byte> bytes) {
  while (!bytes.empty()) {
    int32 sent = 0;
    if (!socket_->Send(reinterpret_cast<const uint8*>(bytes.data()), bytes.size(), sent) ||
        sent <= 0) {
      closed_ = true;
      return false;
    }
    bytes = bytes.subspan(sent);
  }
  return true;
}

}  // namespace sim
