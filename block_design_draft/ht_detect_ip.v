//-----------------------------------------------------------------------------
// Module      : ht_detect_ip   (DRAFT, for review)
// Description : Wrapper for packaging as one Vivado custom IP. It only
//               connects the two existing, unchanged AXI4-Lite slaves:
//                 s00_axi  controller (FIFO, registers, Trojans)
//                 s01_axi  monitor    (ring oscillator sensors, status)
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module ht_detect_ip #(
    parameter TROJAN_INCLUDE  = 0,
    parameter TROJAN_FORCE_EN = 0,
    parameter T3_NUM_BRAM     = 32
) (
    input  wire        aclk,
    input  wire        aresetn,

    input  wire [11:0] s00_axi_awaddr,
    input  wire [2:0]  s00_axi_awprot,
    input  wire        s00_axi_awvalid,
    output wire        s00_axi_awready,
    input  wire [31:0] s00_axi_wdata,
    input  wire [3:0]  s00_axi_wstrb,
    input  wire        s00_axi_wvalid,
    output wire        s00_axi_wready,
    output wire [1:0]  s00_axi_bresp,
    output wire        s00_axi_bvalid,
    input  wire        s00_axi_bready,
    input  wire [11:0] s00_axi_araddr,
    input  wire [2:0]  s00_axi_arprot,
    input  wire        s00_axi_arvalid,
    output wire        s00_axi_arready,
    output wire [31:0] s00_axi_rdata,
    output wire [1:0]  s00_axi_rresp,
    output wire        s00_axi_rvalid,
    input  wire        s00_axi_rready,

    input  wire [11:0] s01_axi_awaddr,
    input  wire [2:0]  s01_axi_awprot,
    input  wire        s01_axi_awvalid,
    output wire        s01_axi_awready,
    input  wire [31:0] s01_axi_wdata,
    input  wire [3:0]  s01_axi_wstrb,
    input  wire        s01_axi_wvalid,
    output wire        s01_axi_wready,
    output wire [1:0]  s01_axi_bresp,
    output wire        s01_axi_bvalid,
    input  wire        s01_axi_bready,
    input  wire [11:0] s01_axi_araddr,
    input  wire [2:0]  s01_axi_arprot,
    input  wire        s01_axi_arvalid,
    output wire        s01_axi_arready,
    output wire [31:0] s01_axi_rdata,
    output wire [1:0]  s01_axi_rresp,
    output wire        s01_axi_rvalid,
    input  wire        s01_axi_rready
);

    wire [63:0] trojan_status;

    axi4_lite_slave #(
        .ADDR_WIDTH      (12),
        .TROJAN_INCLUDE  (TROJAN_INCLUDE),
        .TROJAN_FORCE_EN (TROJAN_FORCE_EN),
        .T3_NUM_BRAM     (T3_NUM_BRAM)
    ) u_controller (
        .s_axi_aclk (aclk), .s_axi_aresetn (aresetn),
        .s_axi_awaddr (s00_axi_awaddr), .s_axi_awprot (s00_axi_awprot),
        .s_axi_awvalid (s00_axi_awvalid), .s_axi_awready (s00_axi_awready),
        .s_axi_wdata (s00_axi_wdata), .s_axi_wstrb (s00_axi_wstrb),
        .s_axi_wvalid (s00_axi_wvalid), .s_axi_wready (s00_axi_wready),
        .s_axi_bresp (s00_axi_bresp), .s_axi_bvalid (s00_axi_bvalid),
        .s_axi_bready (s00_axi_bready),
        .s_axi_araddr (s00_axi_araddr), .s_axi_arprot (s00_axi_arprot),
        .s_axi_arvalid (s00_axi_arvalid), .s_axi_arready (s00_axi_arready),
        .s_axi_rdata (s00_axi_rdata), .s_axi_rresp (s00_axi_rresp),
        .s_axi_rvalid (s00_axi_rvalid), .s_axi_rready (s00_axi_rready),
        .ctrl_enable (), .ctrl_clear (), .ctrl_cnt_clear (), .data_in (),
        .trojan_cfg (), .act_mode (), .trojan_status (trojan_status)
    );

    monitor_axi_slave #(.ADDR_WIDTH (12)) u_monitor (
        .s_axi_aclk (aclk), .s_axi_aresetn (aresetn),
        .s_axi_awaddr (s01_axi_awaddr), .s_axi_awprot (s01_axi_awprot),
        .s_axi_awvalid (s01_axi_awvalid), .s_axi_awready (s01_axi_awready),
        .s_axi_wdata (s01_axi_wdata), .s_axi_wstrb (s01_axi_wstrb),
        .s_axi_wvalid (s01_axi_wvalid), .s_axi_wready (s01_axi_wready),
        .s_axi_bresp (s01_axi_bresp), .s_axi_bvalid (s01_axi_bvalid),
        .s_axi_bready (s01_axi_bready),
        .s_axi_araddr (s01_axi_araddr), .s_axi_arprot (s01_axi_arprot),
        .s_axi_arvalid (s01_axi_arvalid), .s_axi_arready (s01_axi_arready),
        .s_axi_rdata (s01_axi_rdata), .s_axi_rresp (s01_axi_rresp),
        .s_axi_rvalid (s01_axi_rvalid), .s_axi_rready (s01_axi_rready),
        .trojan_status (trojan_status)
    );

endmodule
