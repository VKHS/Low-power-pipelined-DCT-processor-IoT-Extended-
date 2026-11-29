// ============================================================================
// tb_pdct_stream.v -- self-checking test bench for the streaming 16-, 32-, 64-
// and 128-point processors (rtl/gen/pdct<M>_<mode>.v)
// ----------------------------------------------------------------------------
// Streams vectors/<set>_stim.hex ({in_valid, in_data} per clock, including
// paused clocks) and checks every valid output word against
// vectors/<set>_expect.hex bit for bit, the out_index sequence 0 .. M-1, and
// the clock of the first valid output (vectors/manifest.json: first_out_clock).
// The processor is chosen with the DUT macro:
//
//   iverilog -g2005 -DDUT=pdct32_paper -s tb_pdct_stream -P tb_pdct_stream.M=32 \
//            -P tb_pdct_stream.W=12 ... -o build/tb rtl/*.v rtl/gen/pdct32_paper.v \
//            sim/tb_pdct_stream.v
//   vvp build/tb +stim=vectors/p32_paper_w12_stim.hex +expect=vectors/p32_paper_w12_expect.hex
//
// scripts/run_rtl.py runs every set with its parameters.
// ============================================================================
`timescale 1ns/1ps
`ifndef DUT
`define DUT pdct32_paper
`endif

module tb_pdct_stream;
    parameter M         = 32;
    parameter KB        = 5;
    parameter W         = 12;
    parameter N_STIM    = 1591;
    parameter N_EXP     = 1280;
    parameter FIRST_OUT = 159;

    reg                 clk, rst, in_valid;
    reg  signed [7:0]   in_data;
    wire                out_valid;
    wire [KB-1:0]       out_index;
    wire signed [W-1:0] out_data;

    `DUT #(.W(W), .B_IN(8), .F_IN(0)) dut (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data),
        .out_valid(out_valid), .out_data(out_data), .out_index(out_index));

    reg [8:0]       stim [0:N_STIM-1];
    reg [W-1:0]     expv [0:N_EXP-1];
    reg [8*512-1:0] stim_file, exp_file;
    integer         i, n_out, errors, cyc;
    reg             running;

    initial clk = 1'b0;
    always #5 clk = ~clk;

    always @(posedge clk) begin
        if (running) begin
            if (out_valid === 1'b1) begin
                if (n_out == 0 && cyc != FIRST_OUT) begin
                    $display("LATENCY ERROR: first output at clock %0d, expected %0d", cyc, FIRST_OUT);
                    errors = errors + 1;
                end
                if (n_out >= N_EXP) begin
                    // flush words after the last frame are not checked
                end else begin
                    if (out_data !== expv[n_out]) begin
                        if (errors < 10)
                            $display("MISMATCH #%0d (clock %0d): got %h, expected %h", n_out, cyc, out_data, expv[n_out]);
                        errors = errors + 1;
                    end
                    if (out_index !== (n_out % M)) begin
                        if (errors < 10)
                            $display("INDEX ERROR #%0d: out_index %0d", n_out, out_index);
                        errors = errors + 1;
                    end
                end
                n_out = n_out + 1;
            end else if (out_valid !== 1'b0) begin
                $display("ERROR: out_valid unknown at clock %0d", cyc);
                errors = errors + 1;
            end
            cyc = cyc + 1;
        end
    end

    initial begin
        if (!$value$plusargs("stim=%s", stim_file))
            stim_file = "vectors/p32_paper_w12_stim.hex";
        if (!$value$plusargs("expect=%s", exp_file))
            exp_file = "vectors/p32_paper_w12_expect.hex";
        $readmemh(stim_file, stim);
        $readmemh(exp_file, expv);

        rst = 1'b1; in_valid = 1'b0; in_data = 8'd0;
        n_out = 0; errors = 0; cyc = 0; running = 1'b0;
        repeat (4) @(posedge clk);
        @(negedge clk);
        rst = 1'b0;

        for (i = 0; i < N_STIM; i = i + 1) begin
            in_valid = stim[i][8];
            in_data  = stim[i][7:0];
            running  = 1'b1;
            @(negedge clk);
        end
        running = 1'b0;
        in_valid = 1'b0;
        @(negedge clk);

        if (n_out < N_EXP) begin
            $display("ERROR: %0d outputs, expected %0d", n_out, N_EXP);
            errors = errors + 1;
        end
        if (errors == 0)
            $display("PASS: %0d-point W=%0d -- %0d coefficients bit-exact, first output at clock %0d",
                     M, W, N_EXP, FIRST_OUT);
        else
            $display("FAIL: %0d-point W=%0d -- %0d errors", M, W, errors);
        $finish;
    end
endmodule
