% Copyright (c) 2025 Christian Herglotz

% Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the “Software”), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

% The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

% THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.


% This script evaluates and visualizes the overall energy consumption of video streaming systems

%% Statistics for sum
% Hints:
% N: size of a set
% t: time in seconds
% b: bitrate
% Tx / Rx: transmit/receive
% p: power
% e: energy
% UT: user terminal (user device)
% VP: video provider
% eta: power usage effectiveness
% NW: network

E_showAll = [];
for i=1:4
if i==1
%% For on-demand
% Video properties
t_Rx = 2*3600; % Duration of movie
t_Tx = 2*3600;
t_Tx_Rx = 0;
b_r = 5; % Mbps

% UT
N_D = [0 0 0 100e6 0]; % Number of end-user devices
N_UT_Rx = 365/2; % requests per device
N_UT_Tx = 0;
N_UT_Tx_Rx = 0;
indNW = 1; % 1: fixed, 2: mobile

% VP
N_servers = 1000;
N_VP_Tx = sum(N_D.*N_UT_Rx);
N_VP_trans = 1000;
N_VP_Rx = N_VP_trans;
N_VP_copy = N_VP_trans*(N_servers-1)*0.5; % Movies multiplied with versions multiplied with surrogate servers
N_VP_store = N_VP_copy + N_VP_trans;
indTransc = 2; % 1 is HW, 2 is SW

elseif i==2
%% For IPTV
% Video properties
t_Rx = 2*3600; % Duration of movie
t_Tx = 365*24*3600;
t_Tx_Rx = 0;
b_r = 10; % Mbps

% UT
N_D = [0 0 0 100e6 0]; % Number of end-user devices
N_UT_Rx = 365/2;
N_UT_Tx = 0;
N_UT_Tx_Rx = 0;
indNW = 1; % 2: mobile, 1: fixed

% VP
N_servers = 1;
N_VP_Tx = sum(N_D.*N_UT_Rx);
N_VP_trans = 1;
N_VP_Rx = N_VP_trans;
N_VP_copy = 0; % Movies multiplied with versions multiplied with surrogate servers
N_VP_store = 0;
indTransc = 1; % 1 is HW, 2 is SW

elseif i==3
%% For social media
% Video properties
t_Rx = 5*60; % Duration of movie
t_Tx = 5*60;
t_Tx_Rx = 0;
b_r = 5; % Mbps

% UT
N_D = [100e6 0 0 0 0];
N_UT_Rx = 365*12;
N_UT_Tx = 365*12/10;
N_UT_Tx_Rx = 0;
indNW = 2; % 2: mobile, 1: fixed

% VP
N_servers = 1000;
N_VP_trans = sum(N_UT_Tx*N_D);
N_VP_Rx = N_VP_trans;
N_VP_copy = 0;%N_VP_trans*N_surrogate; % Movies multiplied with versions multiplied with surrogate servers
N_VP_Tx = sum(N_D.*N_UT_Rx);
N_VP_store = N_VP_trans + N_VP_copy;
indTransc = 3;%2; % 1 is HW, 2 is SW, 3 is another try

else
%% For teleconferencing
b_r = 2; % Mbps
t_Rx = 0;
t_Tx = 0;
t_Tx_Rx = 3600;

% UT
N_D = [25e6 25e6 25e6 0 25e6];
N_UT_Rx = 0;
N_UT_Tx = 0;
N_UT_Tx_Rx = 365;
indNW = 1; % 2: mobile, 1: fixed

% VP
N_servers = 1000;
N_VP_trans = 0;
N_VP_Rx = N_VP_trans;
N_VP_copy = 0;%N_VP_trans*N_surrogate; % Movies multiplied with versions multiplied with surrogate servers
N_VP_Tx = 0;
N_VP_store = N_VP_trans + N_VP_copy;
indTransc = 1; % 1 is HW, 2 is SW

end

%% Energy parameters:
% UT
p_UT_0 = [.805 10 20 100 100]; % Order: Smartphone, Tablet, Laptop, TV, PC
p_UT_Rx = [1.524 0 0 0 0];
p_UT_Tx = [1.809 0 0 0 0];

% VP
eta_VP = 1.08;
p_VP_enc = [.2 90000 1000]; % in W
p_VP_dec = [.719 24.42 24.42]; % in W
e_VP_store = .59; % Wh per MB
e_VP_Rx = .624*10^-3; % Wh per MB
e_VP_Tx = .624*10^-3; % Wh per MB
E_VP_0 = 5.57*10^6;

% NW
p_NW_UT_0 = [1.5 .2]; % in W Fixed BB and Mobile BB access
p_NW_UT_r = [0.03 0.03]; % W/Mbps

% All parameters taken from
% Herglotz, C., Kränzler, M., Schober, R., & Kaup, A. (2023). Sweet Streams Are Made of This: The System Engineer’s View on Energy Efficiency in Video Communications [Feature]. IEEE Circuits and Systems Magazine, 23(1), 57-77.


%% Calculate the model
E_UT = (N_D.*N_UT_Rx.*t_Rx.*(p_UT_0 + p_UT_Rx) + ...
    N_D.*N_UT_Tx.*t_Tx.*(p_UT_0 + p_UT_Tx) + ...
    N_D.*N_UT_Tx_Rx.*t_Tx_Rx.*(p_UT_0 + p_UT_Tx + p_UT_Rx))/3600; % Vector with energie related to device type

B_r = b_r*t_Rx/8;
E_VP_0 = eta_VP*(N_servers)*E_VP_0;
E_VP_Tx = eta_VP*(N_VP_Tx)*B_r*e_VP_Rx;
E_VP_Rx = eta_VP*(N_VP_Rx)*b_r*t_Tx/8*e_VP_Tx;
E_VP_copy = eta_VP*N_VP_copy*B_r*e_VP_Tx;
E_VP_dec = eta_VP*N_VP_trans*t_Tx*p_VP_dec/3600;
E_VP_enc = eta_VP*N_VP_trans*p_VP_enc/3600*t_Tx;
E_VP_store = eta_VP*(N_VP_store)*B_r/8*e_VP_store;

E_NW_UT = sum(N_D*(N_UT_Rx.*t_Rx+N_UT_Tx.*t_Tx+N_UT_Tx_Rx.*t_Tx_Rx).*(p_NW_UT_0(indNW)+p_NW_UT_r(indNW)*b_r))/3600;
E_NW_VP = N_VP_copy*t_Rx*(p_NW_UT_0(1)+p_NW_UT_r(1)*b_r)/3600;


E_together = [E_UT E_VP_0 E_VP_Tx E_VP_Rx E_VP_copy E_VP_dec(indTransc) E_VP_enc(indTransc) E_VP_store E_NW_UT E_NW_VP];
E_together = [sum(E_together) sum(E_together(:,1:5)) sum(E_together(:,6:12)) sum(E_together(:,13:14)) E_together];
 E_showAll = [E_showAll; E_together];
end


