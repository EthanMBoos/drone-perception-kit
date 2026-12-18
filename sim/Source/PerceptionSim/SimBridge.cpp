#include "SimBridge.h"

#include "Common/TcpSocketBuilder.h"
#include "Interfaces/IPv4/IPv4Address.h"
#include "Interfaces/IPv4/IPv4Endpoint.h"
#include "SocketSubsystem.h"
#include "Sockets.h"

FSimBridge::~FSimBridge()
{
	if (Socket)
	{
		Socket->Close();
		ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->DestroySocket(Socket);
	}
}

bool FSimBridge::Connect(const FString& Host, int32 Port)
{
	FIPv4Address Address;
	if (!FIPv4Address::Parse(Host, Address)) return false;
	// The Python side may still be loading its models, so keep trying for a minute.
	for (int32 Try = 0; Try < 120; ++Try)
	{
		Socket = FTcpSocketBuilder(TEXT("PerceptionSimBridge")).AsBlocking().WithSendBufferSize(4 << 20).Build();
		if (Socket->Connect(*FIPv4Endpoint(Address, Port).ToInternetAddr())) return true;
		ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->DestroySocket(Socket);
		Socket = nullptr;
		FPlatformProcess::Sleep(0.5f);
	}
	return false;
}

bool FSimBridge::SendAll(const uint8* Data, int32 Count)
{
	while (Count > 0)
	{
		int32 Sent = 0;
		if (!Socket->Send(Data, Count, Sent) || Sent <= 0) return false;
		Data += Sent;
		Count -= Sent;
	}
	return true;
}

bool FSimBridge::ReceiveAll(uint8* Data, int32 Count)
{
	while (Count > 0)
	{
		int32 Read = 0;
		if (!Socket->Recv(Data, Count, Read) || Read <= 0) return false;
		Data += Read;
		Count -= Read;
	}
	return true;
}

bool FSimBridge::Exchange(const FString& Header, const TArray<uint8>& Rgb, const TArray<float>& Depth, FString& Answer)
{
	if (!Socket) return false;
	FTCHARToUTF8 Json(*Header);
	const uint32 Length = Json.Length();
	if (!SendAll((const uint8*)"PKF1", 4) || !SendAll((const uint8*)&Length, 4) ||
		!SendAll((const uint8*)Json.Get(), Length) || !SendAll(Rgb.GetData(), Rgb.Num()) ||
		!SendAll((const uint8*)Depth.GetData(), Depth.Num() * sizeof(float)))
	{
		return false;
	}
	uint32 AnswerLength = 0;
	if (!ReceiveAll((uint8*)&AnswerLength, 4) || AnswerLength > (1 << 20)) return false;
	TArray<uint8> Bytes;
	Bytes.SetNumZeroed(AnswerLength + 1);
	if (!ReceiveAll(Bytes.GetData(), AnswerLength)) return false;
	Answer = UTF8_TO_TCHAR((const char*)Bytes.GetData());
	return true;
}
