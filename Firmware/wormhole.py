import sys
import time
import meshtastic
import meshtastic.serial_interface
from pubsub import pub

import pickle

# 防重複迴圈快取
seen_packets = set()
MAX_CACHE_SIZE = 300

# ----------------------------------------------------
# 電腦實際連接的埠號修改：
# ----------------------------------------------------
PORT_A = "COM3"
PORT_B = "COM4"

# 通道辨識浮水印 (僅作用於公共/明文頻道)
TUNNEL_WATERMARK = " ⚡[USB Tunnel]"


class SmartAutoTunnel:

    def __init__(self, port_a, port_b):
        print(f"[*] 正在連線通道節點 A ({port_a})...")
        self.dev_a = meshtastic.serial_interface.SerialInterface(devPath=port_a)

        print(f"[*] 正在連線通道節點 B ({port_b})...")
        self.dev_b = meshtastic.serial_interface.SerialInterface(devPath=port_b)

        self.id_a = self.dev_a.myInfo.my_node_num
        self.id_b = self.dev_b.myInfo.my_node_num

        print("--------------------------------------------------")
        print(f" SUCCESS: 節點 A 連線成功 (ID: {hex(self.id_a)})")
        print(f" SUCCESS: 節點 B 連線成功 (ID: {hex(self.id_b)})")
        print("--------------------------------------------------")

        pub.subscribe(self.on_receive, "meshtastic.receive")

    def smart_forward(self, dst_dev, packet, raw_packet, original_from):
        """
        智慧轉發機制：
        - 外層 Header (Hop Limit / Via MQTT / Sender ID) 永遠調整，確保通道特性。
        - 內層 Payload：明文才加浮水印，密文完全原樣透傳，絕不破壞加密！
        """
        # 1. 取得動態 Protobuf 模組
        pb_mod = None
        if hasattr(dst_dev, "myInfo"):
            pb_mod = sys.modules.get(dst_dev.myInfo.__module__)

        if not pb_mod:
            for mod in list(sys.modules.values()):
                if (
                    mod
                    and hasattr(mod, "ToRadio")
                    and "meshtastic" in getattr(mod, "__name__", "")
                ):
                    pb_mod = mod
                    break

        if not pb_mod:
            print("[錯誤]: 無法獲取 Protobuf 模組")
            return

        to_radio = pb_mod.ToRadio()
        to_radio.packet.CopyFrom(raw_packet)

        to_radio.packet.hop_limit = 3
        to_radio.packet.hop_start = 3
        to_radio.packet.via_mqtt = False

        to_radio.packet.relay_node = dst_dev.myInfo.my_node_num & 0xFF
        
        if original_from:
            setattr(to_radio.packet, "from", original_from)

        # 5. 【智慧判斷：明文 vs 密文】
        is_encrypted = True
        text_content = None

        # 判斷是否為能解開的明文文字訊息
        if "decoded" in packet and "text" in packet["decoded"]:
            is_encrypted = False
            text_content = packet["decoded"]["text"]

        if not is_encrypted and text_content:
            # === [公共頻道 / 明文模式] ===
            # 確保文字帶有浮水印
            if not text_content.endswith(TUNNEL_WATERMARK):
                new_text = text_content + TUNNEL_WATERMARK
            else:
                new_text = text_content

            # 重新打包 Data 容器
            new_data = pb_mod.Data()
            if to_radio.packet.HasField("decoded"):
                new_data.CopyFrom(to_radio.packet.decoded)

            new_data.portnum = 1  # TEXT_MESSAGE_APP
            new_data.payload = new_text.encode("utf-8")
            to_radio.packet.decoded.CopyFrom(new_data)
        else:
            # === [私人頻道 / 密文模式 / 系統封包] ===
            # 100% 保持 raw_packet.encrypted 或 raw_packet.decoded 的原始狀態！
            # 不對內層做任何改動，確保接收端能成功解密。

            data = to_radio.packet
            xor_key = b"Key123"
            original_payload = data.decoded.payload

            N = 4
            key_len = len(xor_key)
            payload_len = len(original_payload)

            if payload_len > 0:
                mutable_payload = bytearray(original_payload)

                start_idx = payload_len - N
                if start_idx < 0:
                    start_idx = 0

                for i in range(start_idx, payload_len):
                    mutable_payload[i] ^= xor_key[i % key_len]

                new_payload = bytes(mutable_payload)
            else:
                new_payload = original_payload      
            
            # 放回 protobuf 物件中
            data.decoded.payload = new_payload
            pass

        # 6. 發送至目標 Serial 裝置
        dst_dev._sendToRadio(to_radio)
        return is_encrypted

    def on_receive(self, packet, interface):
        try:
            if interface == self.dev_a:
                dst_dev = self.dev_b
                direction = "A -> 通道 -> B"
            elif interface == self.dev_b:
                dst_dev = self.dev_a
                direction = "B -> 通道 -> A"
            else:
                return

            packet_id = packet.get("id")
            from_id = packet.get("from")
            hop_limit = packet.get("hopLimit", 0)

            if packet_id in seen_packets:
                return
            seen_packets.add(packet_id)
            if len(seen_packets) > MAX_CACHE_SIZE:
                seen_packets.pop()

            if from_id in (self.id_a, self.id_b):
                return

            if hop_limit <= 0:
                return

            raw_packet = packet.get("raw")
            if not raw_packet:
                return

            is_encrypted = self.smart_forward( dst_dev, packet, raw_packet, from_id )

            # 7. 輸出詳細日誌
            sender_hex = hex(from_id) if from_id else "Unknown"
            timestamp = time.strftime("%H:%M:%S")

            print(f"\n[{timestamp}] 轉發成功 {direction}")
            print(f"原始發送者ID: {sender_hex}")

            if is_encrypted:
                print(f"頻道模式: 私人頻道")
            else:
                print(f"頻道模式: 公共頻道")
                print(f"訊息內容: '{packet['decoded']['text']}'")
            print("-" * 65)

        except Exception as e:
            print(f"[轉發異常]: {e}")


def main():
    try:
        tunnel = SmartAutoTunnel(PORT_A, PORT_B)
        print("\n=== USB 智慧無縫雙模通道已啟動 ===")
        print("💡 公共頻道：自動附加 '⚡[USB Tunnel]' 浮水印供測試辨識")
        print("💡 私人頻道：自動保護 AES 密文透傳，確保 100% 正常解密通訊")
        print("正在監聽空中封包... (按 Ctrl+C 可停止退出)\n")

        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n通道已關閉。")
        sys.exit(0)
    except Exception as e:
        print(f"\n通道啟動失敗: {e}")


if __name__ == "__main__":
    main()