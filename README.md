# LoRa-Mesh-Security  
中原大學資工系大四專題  
題目: 基於Meshtastic網狀網路之攻擊實作與安全性分析  
摘要: 本研究以Meshtastic網狀網路為研究對象，使用六塊Heltec V3 LoRa開發板建構多節點實驗環境，並以Meshtastic韌體v2.7.15作為主要實驗版本，針對網路中可能發生的安全問題，自行設計並實作replay attack、sybil attack和wormhole attack三種攻擊，觀察其對節點運作及訊息傳輸所造成的影響。實驗結果顯示，replay attack可在特定條件下使先前傳送的舊訊息再次出現在接收端；sybil attack則能透過建立多個不同的節點身分，使攻擊者以多個身分發送訊息，影響使用者對節點及訊息來源的判斷；wormhole attack則透過建立額外的快速傳輸通道，並結合封包篡改，使接收端無法正常接收訊息。在防禦方面，本研究針對replay attack嘗試加入序列號驗證機制，實驗中成功辨識並阻擋重複傳送的封包；針對sybil attack則實作Challenge-Response機制，透過節點回應狀態進行初步驗證，但仍可能因通訊延遲造成誤判，且無法確認不同節點身分是否由同一個實體控制，至於wormhole attack受限於目前實驗環境，尚無法取得足夠資訊建立可靠的防禦機制，因此本研究未進一步實作其防禦功能。  
Demo影片連結: https://drive.google.com/file/d/1dMt0TZ05HWz0UiGALva-TezEvqx82fF6/view?usp=sharing  
備註: 詳細內容都在報告當中，此實驗當中可能有不嚴謹處或是些許錯誤，參考時請先查證，影片中只包含攻擊部分。  
