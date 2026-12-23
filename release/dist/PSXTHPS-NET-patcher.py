#!/usr/bin/env python3
"""
PSXTHPS-NET patcher - Tony Hawk's Pro Skater 1, 2, 3 e 4 (USA) com link pela internet

Aplica o patch de jogo online numa COPIA do seu CD (bin/cue). O CD original nao e alterado.
O jogo e reconhecido sozinho pelo executavel do CD.

  python PSXTHPS-NET-patcher.py "Tony Hawk's Pro Skater 2.cue"
  python PSXTHPS-NET-patcher.py JOGO.cue --out PASTA

Tambem funciona arrastando o .cue para cima do patcher.
Este arquivo nao contem dados do jogo: so as diferencas do patch.
"""
import argparse
import base64
import hashlib
import os
import re
import shutil
import struct
import sys
import zlib

VERSION = "v1.0"
# jogo -> (nome, executavel no CD, sha256 do original, tamanho, sha256 do resultado, diff comprimido)
GAMES = {
    "thps1": ("Tony Hawk's Pro Skater (USA, SLUS-00860)", "SLUS_008.60", "57563b709bcf3d6213a21879a594383ce0829236c7a277f15b0e24c17a6cb3f6", 841728, "bbddaeac7b173a3e0a39bb724ef6a0b8867d947f5437d976d14896e0b5b550d0",
        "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"),
    "thps2": ("Tony Hawk's Pro Skater 2 (USA, SLUS-01066)", "SLUS_010.66", "29f7f46814ab963822eb7505b27a15ded0eddb2516a487acc41f678c49262344", 864256, "1eeb0ad9b5a546c7be4f67a75289ad05149a5bc9626dbb04f745ef7da5710be2",
        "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"
        "I9ENx5fPk+GcBFgTvPujPpLj/P8DTpAFIw=="),
    "thps3": ("Tony Hawk's Pro Skater 3 (USA, SLUS-01419)", "SLUS_014.19", "77510d86085bc99598cf2f3a16056a56da8afd80e09277ea4c5148a536664601", 866304, "93cd442337ed6a00cd5e77cd621b53fe2c4ef40510099d94965062bbf4569e4e",
        "eNqNew9wFNeZ59eve6QBjaAFQh682ExLrWGMtWSQJza3O9kdRsMfZ3EisGqNU+yWVhIOVUtd4YRL"
        "IMF2Iwkf3hqjiSzbpMqVmowkwvqawU6wg7ecWAU2ixPfHXeharlbx6UQLnBZ1y1XhXPk4t2+3/fe"
        "69Egk+RU1TXd7//7/v6+7z29FCcyieiXnnl+oPa6b3/t1ftR7XX0HiN87bog5Ou7T5mt/6Re7z5o"
        "ph8xwwYfzr0mtlvy9W+fMoufiYSlW9bXXq/9o3o99KR55Z/U68Z95tSDjfL1s55Z/qx69YbNeO8C"
        "Eng9+pOj/xijqEF0/X81e3v/99yTwhPDU6orL1xv9nZfv7Vdpu77lX++tW47vt9E/VE8fY98PtG7"
        "Zf2jG7YRbXnwc3+W6NafD+P78z3rt2A1j6x/sO/Bz21KbPz8tlrb62bMilsZK2ftskoWUeUqxX68"
        "VMTqf8OH+kXuX39jum68h6h/JEf6L0qzpnzpH83Vf98MfrCK6K2TBVrglmmhu+Bmznj5/Rj94n6U"
        "joUto/SDVUEwmg5oOk2rI5RMHCIQ0gUd04Jyds62yLHz64Ignw6CQffXwV9ZTiJXm0UsiZBYEWHO"
        "lMWaCBk0XBY0UuZ6E2X4LqGuhLISLRHUmaoQrWC+D5c6U5NEbUKO1WlXKKDR9HoSrkXDtgOZ+zLe"
        "BQ238jyQKpfbOXY/XcPOmjyRvf4f8xmbXjnpeB61YqdEG4qf+XdmjNtz/Q3Uh2UWWckYyjavmSuL"
        "6rK+urIYyrhv8d25MluXlerKWlHWjLLdh+bK4rpsV13ZCpRhbWNY5xivPw568/p53bzmDWjD62/y"
        "TOxnMMPrJBrwN9T2YWIfg5novPIYyjevGczEblPeh3L7NuMU3x3MtN6mvITy+LzyZpTvPjSYWXGb"
        "8nA/u1DPdeG+WIZGggp4lu9qhOws8hqypaYzrmMX6Anwbwf1QB5G3QRNrwvLd9AGKSuQE/cS6NJK"
        "r54M6BuQNQtr+i7ev5t2UgmRAK1W0PdOrpH8AM8hg/zupHLCIMvlNos8G/PZySdpqescztEM6nfQ"
        "0gq3ndFtxeoWCr95vXPvnd07yExinjGHNYy+XMZ8Y1jDGNY0ZlDe3UWiupuoGvIyhT3zmr2VkCE7"
        "nwnXyOvmffA6iXqKSn4H039B/aDJEqyxN+mtbMn22mvvXwR5SbQ97PaSOMLtPkW51lJTIbkb37vI"
        "lGWr7R5KoJzf9+h2DaDveuz7AEXGL2D9e7Cu7q9AnfG3t65NL9rsRR23WU4RN2yzT7ex0CaPNqf1"
        "OPvQdv7cC9EmXBOXOXEhdtBQiWmCsiqRW+nHuEwH6G4xSiNyz/eir4m+ap4Rv5c8H7/FUlP+iKof"
        "oJWoD8yBtGMPM43cZxo2lJ6E3i+kSqvqM6zpl++KgAb49mM0cESXuXjH/J2VkAf19H456Jc0w3xJ"
        "C+XYg5o3PkTLqB907kmqfQ0Xd+k1836ba7RWcy+UPOlJ7tXfDbp+n/5u1HvkNi/TwIS0xlY+8zeg"
        "Cb6nXqZhWRb8Jp/G+xSvVbUdmmB5q5czlq0vyH0UpkIZuyb14q2Td2jZXwQdzMaG5Nwmebbj5ehf"
        "tH6uZDlPkLi9zVFjKD22sgVnNLPIi2Atk/AQ/T7R00Vl2/vBp36/1FT2H6L+8hY8cD/gRb+/B89x"
        "fHv4ncJzHg/P2UeP+XadX+E5WbZLTZvdLWR+4yES32D73hEfoA7wOqB8ejnoGIBPLvSC+20n8WzI"
        "V7yfgB1J3YU2bFMLTj7TETeJ15tom4YvaEDbTUWbpor/Cr+0ncwTvUQn2L5Y1HCijxpP8DpQ77Oc"
        "NclxTIwzmFlMw2nPFvBrwtiOPg+R9e0YFUDPnZBdC30jJ0L/Nltnk3g/TH/orxsHLY+S9YKyQQlR"
        "hL4cJXHMgOyyHJs00Iqy6rKvmtHnqaUyQeZ4AXVNKOdxX6LIkSn0MajiBlRImzTS6tgRwe3hMKvP"
        "RLaWXyKrinlqcsFrSmheKtpuhK01XebrYXpbysMWHieXoyKdkd+btWy+QGdKL9LZ0lF6e0L6YfCh"
        "kUZslqVE2yDoORDqmftvsQZ8+yHdWafYxp6is/4ExshL/RxofYXe9p/H9xsYm/v+IQ3Iuf6Ozpbf"
        "RB2Pw9/s0xvQnvf/PL1devsrSgbD+pWaJuE4f6DX/Kbewx1a347T35ee120W0SbopOgs6TYLpL+x"
        "sJdR9yV6p8h2xqDL7nE6U2Z+lOkdtj0+9zlOhRLjiT3U4x+gQnm+3NbznG3RCtCXbXoztbcp/WPa"
        "97oe+CckXhloZb7f+VW1L373YBffwP5Gwcv69ly/BvL+BNqYGI/bqnaiOqrta2gzE7T2j7g/xoKc"
        "LHEX0bZW5jf7RpY5lr0JyFZZyx6vBcSoHsYDsFUN1/AS5PCwHjtKPa1KHqzxjzQfXiQx/iLG4bYv"
        "kKhYmEeVq7LD6P8C3g9jTNDiFlsVyiT7QaaRA+54K63sF+zRjLcyklUY4KzbZ09nXNAxQaekjwz9"
        "I9tLlkHnaD855RmyieVteCrRxvI4VWR5FLAbzbBzKPNDv+mttGHvbWBZd/xLmu6k9wi7kf51kANP"
        "tiUTbY8leyEjfXS26NjbYPu/hPp++MUzfh/9Vx8+ZUmpaaRmt9F3Hdvs+f5kHezUAvQL91ZqOgRc"
        "d6b4Mk1O8BptYmx1BjZ0ZCq0xdjvGPb7Cfse2vVZrcf1NoXp8raWExPzMY5ZcLNf7s7X+0tq+YBd"
        "HYddHef3Vuhevb72kSXbdkhfN9jVLP1dR3JO360jzbClBWcaNnSgCNtZ5X0Af1Zh/4BxBnxuP1Nn"
        "F/Du3w2bDMwg5X0Gtn8vyvbhCff8u+xVX6zgs46yvVroGdm3H3AyC24mKD076t5OB5Xe9NTownTy"
        "Sfm9vySvlf3ed7QMM7/Yb+Y4dqGeqUGsDzELnvUW/3orG1F/NcP8265l8y8hk97KBvD5XOZzaL9E"
        "9p2dYvl7ICrcUhNj30l8X8ZzprgqajK2TcOX2C+DzzxGrxzDwhijoPskpF9hAm73m0DZLU3nzAPf"
        "asi+uv9chtdKLXnIUEuSZRzrnYjT04T4Cn7JhF8C/mwR8JM9NCP9lPrtqPtdkgAOSwyTaLNItFuU"
        "BJY+Te0V9qum5I/tMo9kWSAyAfb2AbUfwzvz3mU/+vEH0+4+Slf34mk3OirMkyHNk1lqr3orzexe"
        "W2L8oo82ZOQl3v/tPI5keeyQv+FYPE/9WJLXeqyQ307ao/r4ISrteSP4f9kNzLNppsETGPuZhgLs"
        "+TkdQ8zVATfqOOKMy2sJfb2Thq/QOsbyEvICmNBlP/kZsrJBdDSj4sfBYhmYAnG49ik9rRwfljUu"
        "icDn8DfPf6/9NH0U5Gz+7m2ROif90lLoGZdtlWWFUm+It4jbWtltLaMZjtEebmFaHCopGRsopS3g"
        "T/jlVfYG4lib/TPK/Pk4jvW31DTopq2BiQ+AH9NWv7/KVjG0C1x1Qe5d2YEUvX7SecWjLuzNpddq"
        "tvfW+KS36JTK9Kf7zegib1n2Ba1Pl/eFOHHOpih7sodegz2xpD05lvwW+jk2Y99jyS3wzQ8BD8h2"
        "4AnL4mLw8pegE1mWm4svQbvpI1HoUgw+uQMxfwdk+N7ECP0sgD4fLhP7tgLilMDs6N5CF0tO/CwB"
        "r3UrvHaGYrTVN2htkv0y+79nGgbKztEcdCEh/jPWzH3ZZjqJfqGwmSfq6/kbvLhTtvFmBLcDZ8e5"
        "bRBsS4ZtuYzbQ4+SvwpybdxerF5aGyeMHdX7zm6u5zXz2rDHpBOfpCclFhxN8hrnMGdF7uEhaSsQ"
        "r9NIW6mpgj6ToEtFxxMDrVw2n/Z9NOmrtq9WmU9biHVBuODvGHg9Bh7/Vn+TruHxguvrWGcx+5cU"
        "0SvaZjVpv/KGzNmouKZ+DadotBj6lC5jZ5fKx5SlzCnfXyaWK+fwDLGcBfRcmuWO5Ypl75v2qWQK"
        "snh8v4pj7sX4jpcQ5pIW0Kpj9Tft71UM+kYF/hk4Z7jyBGwY6y9A4p0mRZJO4iLot1Gw/rG+rbYv"
        "0P+FjQV2Ljv7Oe7xhI0xOw6nEf8k7nRKveIgta8WsIc8j8fjJXJCtk2RiOi2vwoSd3Pbm/sVHg19"
        "ZLzO9+Hdx9p/L41jXjQ70RL9dMxbkH2+5R78Lsy+0PJZ/DZlX2z5a/w2Zk+1XM2wjXgNNoJtweuw"
        "BTHgpO+3nMusp5jL+ThM+22iLjyFb7N9D4JplA3he7YMz49nZ1ms5rzbO+UwVgljPJN9Izg5fFJk"
        "cxvzmQhscexGuz8yJrICOMp/IJ9BDO9aKD//vXafsZWTirgsH7tihaKQubYRGXftGJR2rMg5QdBZ"
        "ykfEjcAGTme4//ZTnX6HtnHzfbizDj4qxTakIUveOcx5jCyadnMtjTQbHSp22Jsg/5OpXyNOd9YV"
        "iHN+zaDXxZ2f/XQz6Hdh5z2ftnRsSLTx2R1fM6MG7QLvk8/y70p4Q/QxLKzoGsXdD2mxe50WubNB"
        "M+aLZeN3NcGnn7bV2k7aKm6o2od/XnGbYZc4JnTsd4hk7Ae8Fn8Wsf1uW/nv/9DK62Re8Dp5fbz2"
        "lFNJwZ618ryCBlL/oH280oVZCnFLXGM6jh0Qg062G+Z4ABvQpGMk1oFQx7ZInzm96of72d404L3y"
        "HNe1G6Ki8Pacnw3jvvOWsrNpGrJVTsKzz1tvl5lnmaE5m5GxzvrgucRrGetMsRk8ywy1+03wg5e+"
        "Pp0xaIF7NYi6Weuc20KNoJen6a1s0cfBGcRNk0VVdtYPyxfpmIzob1Gvylx7M2hU8X/8NY4fz7no"
        "q/tV0O9sUeWBJn2uC4Kr7pXgZ1afMe3eKr8cX6k8Hq+Z/fIqw6pw/JkyqPrNr5mxFYaosl9kXHMf"
        "Aui1eGB4K2sMcawLT9qay9HV5z64ryNxk8IEjAFWGDn/p5QrH+Q6I/eJWHAu1t4g18LrGzIUPWy2"
        "n54nc9Mqj5d3dxmT/j7U8xxDRtnvol4/gbHTiDUtGfOJNu77i68p/s/375fmyY/KKb568qZQMUGz"
        "jAm8mvxw3NtCU6tuiMiRvYYYV/nqyuT2OpmKQKY+kntPCJYPG/IR1XFkEERYVnxDr0flo16tyRzH"
        "Kc7mkF4b3IT5Hdczfey3CTZgoZszj0Mff15UcbzS1RxdLqo4vgf61WUwDtprKH/XBruCmKzzQ1Gp"
        "2Va8+y4wwUxgAWeZz3LZQtgalPnXdbuGmrxdLt4UL3M57PEZ/4Zg2Zr1c3gsinYadE9nlNrv+e/Q"
        "S4uu3iJb9bEW83LIMHWetN9G3OPuM8SRm0LFQS1fN2M3hKiGOYWfQojfx4NNV6E01RV4Ojl5g6cD"
        "TwY+VcokeMx6e0nniTn3gDr/Vv42Ysyfu/N9JufHwhwyr3Ndnf/Bu/+DYIT9UNcZ9ptHZyVPjv4E"
        "sU0cMQPwIunYKEqepBTn7A0qJJ11OfDmepr3UmoadZ14CVrOrNowznnXLWIncMTP3VzKhr0+RLtF"
        "j99A+fEI9YyHuaIPjcmpRpQ5iRL9xQEz2iWGy/XjC9jKRupNR/C9yGvBPGuTjp0GjuoZ92BSPLOn"
        "7MTTgnMy3K/fHPAdLy1ypqgOGe2SD0WNP+7/upJFnkf5Y5U/Cfk1XPMJPeMs8/z2hM4hgWeyzX4t"
        "L+Ea4c+TzM/reHjclD7TCNe/GPQJKJKFn82EdPLSoEf6aeI1u8DlIX143qg16tLdpqTNYfPsJ+h1"
        "3pycghyu5ljZSVmCaaf2U5GYLXxnrBF+n40NlHmvPD7jtA5jBH4+L/e3Qe+H27mGV6731X/COoUx"
        "stQubcvfyBxwTtxKv4J7CTLKOaJuTSvSa+o0hsv1bXg99+g2jqGwYKfmjWuMyG+nxgO1vrt0XonH"
        "S9bGy8M2FMbZPmaMHp/r1hmFcgfGb8FaQ75e0nm0GOY0wY9wzBz0yGCacg7RMIEL8+O8t7wsx37h"
        "B26XP68/m+E5WL9KTVvd+vMZlUvokLLyTbapwP1vkpLDP5PnHTuTf0fd429QejzMMbxJiSoQV9sb"
        "1F0JZdaSbb+Y/KKWWX4/Tdd0PnTJslLTUJLzBNQynQmx9APfMrOv7uf4b2oCuKbIGCNOZ6GTfNZa"
        "0LF/Qcf+BR3zz/2Kg2Z2gTWYWQJECDxM+XZBy2mEBGTPht8ZdiyaWW5JnJ6DbeBYjG0I57tP0+Uy"
        "x2VhDkflCC5LmdxHl31e72mN/++1txGfAbOMhT4O8uHvaIO/wPc+mU/dmZwCPihrDFAAvnG8MnG+"
        "UlCLO1V3ZsRreCYyVDoPfqs19LeivnqR4N+fMKPnaUnVoi9JOXqPrKoqa6kuo8chFxH3PfSD/3TP"
        "85nTEosuwMayrq0HDuP9oL7KPlb1E9UVpM5/3rUiScwx/gx4xPGEqifwcqesvxCu0RbiXatQ5u/3"
        "qOEIrxfv1dWg8QKtf+dr52Yb5Hc4Ls/BY3JOv6zbzARKh8KY+nfJaohRhg7cGn+H36G/v12ejPF1"
        "wTmXCeOWUPfiEq+UJws0BB/5TpGxZQ4+ImVsRiy3qchnJR2p78BfD/lb4f+20E4/xAybaZcfYpR4"
        "3ZyMQU8HYR5iyGUMVsA8OfrhySx9Hz7r9ZMZxHxpxHtd0LUUdM2F/iWgbyljvOgc78d4lZP3wa40"
        "UF+SzygX08Pd7H/vekLNt/BJZbfWatvToM+AEnvncG0YF6yFLXwM/OzGb7e2Ta3wkSy3Bg243bBF"
        "y7GfUtMrSY7RGSstpkPdOTsi+X3N3DrVDWyO+Acx4yDAyuC6uDVZXgW/wrmCO2hyMsRUAnHqMnp1"
        "MghaMn0aX0VBU6ZXG+rhA9Z8UerVI8kwzxRQA3zKuYyXWAo/IeBrhoGTfyFWYU6iK9jL68XQj3xK"
        "nscwjtzmOtdJOOVZcr1fiATla+edi0EjfFf/QNqdqWSHptEyuV8BPBvG9kr27tP1iItbmcafzOd8"
        "hR4Vg4jlEYPBdpwGLSN8HoxfU/8K/DL+fjHw5JirjDOIT0aO8N2NTruX/kHLOa/HsZ+juNWj16R4"
        "FNXfLfjO2UthC4ZJ3uMwH584b+YnVOzVLlguWJ7aYENCWd5Rh4H+J9ayQ+alK8kc6OmkEDPaZYwz"
        "iXEKE9zXhc1rqOu/va7/dt33EuI9tl8N8JtKvqfHDI2P/w/m4DxdnKZUWSoh+PsFmbcTiOE5Zm9E"
        "zM4xfAQx+zRo+XSJ8xGlpuPJlHHHCfAV35USZy0602dJYoLEMHUZDdNrDGsa+jIGfRmDvoxBX8ag"
        "L2PQlzHoyxj0ZQz6MpbQtmEz9I3zKymJFT1KqDym4JyeoPUNrFuLqTfJ/t48aFMBa24ku5vlPMwV"
        "Mv4i83HXOdwiHG8PR5aMcZMJYK+9xmMlvhehZPzYJDz9EX5fhv49dTHEAsh5iMtUvunWdaa1vw3j"
        "FbZXHMM0yDwur+Nx+Pmaz9TyMuB6TzKeyZUdwx0/qO3NJfhlluU7tAx3oE7KHTwk8HXWNTrYf4DX"
        "A9QOue0x0knXcCtf0GffD8n7ICR43Qms+wv4do3OZBhfe9q+dBod46FcKqzTPq5iLDVvUn+z7X9U"
        "04Ll1tA6zzYhjNXRtnK72Ilp4uQ8cjaXqT7+mH9XZLVl6rkUFuG80PMyLySyKcsav8eKjL8mc8pD"
        "wIQbytin0YBYfuqCyrFDTo25Plb2Ncirk+P7QJHsKSmjj0Em/70898RclZTVULnHaqyQzkNGWP9L"
        "OeqVd2GupO9l7JHL1c6c+EwhbkQrD2u/9NY8/8TrnKjLg8cwHuvjnO6Y0B2V8+Z8t4SO+j7YfwE/"
        "PqDIsQ9IHCs17UkOGWrOr+r84279zfc/OGZlveS4tfIU555zIsT8i3T7m6J2/6WVbdh1EZ4L5mSc"
        "x2UtWpbDMWJfzmf2GS1HRmWMUShybhS6k/T03B2pYcQ35bgTL3N+NiW0DDeAngJjHDbMKsvsYWBS"
        "7mfIu2vp1Z4x5DcCM44aA/5Kau/OSUw3QEVj48Tip5QcBkED4nFq4z1x31o7GXftnFiOdtCVJD97"
        "DIX5I3zOnwDOkjZqhtyn2F5HXGXHZojfmzFms8QCAxjT7XbiBWl33zN2lrpEXvJgdbwiz0Ol/Kdy"
        "Mt9//M/n/MMi8HEx1sPlXXV5pWit3MzaX1bnOgpDbSA+1+E6S96bGUy2Palsq6JLe/LbWOs+0KP/"
        "kMotLmAa6tziLHDfFS1zy7VPyz2peJXUsV5MnqWY2S5L1Pwi3oH9JK61lZwNlP4a87yFsjnZU3KX"
        "k2fMA+WQ9yt0XHmn1vsFpPxcWs+3QO5jIBniobBfWB+Vvngg2WUUJtYYGyZYx5gPa42e2hx/9MSt"
        "fdtY3/DbqueK67FsmZOEPGLNp6QuR6DL0zI//HrLOalP34c+8Z0Kov5yIM8sK7AJZ/GMlLnv78eZ"
        "n8yxsS0p/ESfxyK+4lxG2qBKfW5qJT2dVrZ8p+vZDfIsY7fokTiykYZaZb7XPkZbRE9przElaZ2E"
        "Pzboi11hfnQG86f1uVQGeNE5XaZ1wI7O9ZlanJrFerqAIVPAkC5sZAI2kn0K+5Mt9J2TQxrj/Dnb"
        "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"
        "3R/U"),
    "thps4": ("Tony Hawk's Pro Skater 4 (USA, SLUS-01485)", "SLUS_014.85", "8c9f090b70ece698858ed406bab66cafeb102badc961b605489333e3e72d2bb3", 872448, "521bd746b853a1b044c4eca77a89bc7e6739e79fa9a4dd30db7b8725e75cbdf4",
        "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"
        "0UdynP8vVoE7aQ=="),
}

RAW = 2352

# ---------------- EDC / ECC (Mode 2 Form 1) ----------------
EDC_LUT = []
for _i in range(256):
    _e = _i
    for _ in range(8):
        _e = (_e >> 1) ^ (0xD8018001 if _e & 1 else 0)
    EDC_LUT.append(_e)
ECC_F = [0] * 256
ECC_B = [0] * 256
for _i in range(256):
    _j = ((_i << 1) ^ (0x11D if _i & 0x80 else 0)) & 0xFF
    ECC_F[_i] = _j
    ECC_B[_i ^ _j] = _i


def edc(data):
    e = 0
    for b in data:
        e = (e >> 8) ^ EDC_LUT[(e ^ b) & 0xFF]
    return e


def ecc_block(src, major_count, minor_count, major_mult, minor_inc):
    size = major_count * minor_count
    out = bytearray(major_count * 2)
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            t = src[index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = ECC_F[a]
        a = ECC_B[ECC_F[a] ^ b]
        out[major] = a
        out[major + major_count] = a ^ b
    return out


def fix_mode2_form1(sector):
    struct.pack_into("<I", sector, 0x818, edc(sector[0x10:0x818]))
    addr = bytes(sector[12:16])
    sector[12:16] = b"\0\0\0\0"
    sector[0x81C:0x81C + 172] = ecc_block(sector[0x0C:0x0C + 2340], 86, 24, 2, 86)
    sector[0x8C8:0x8C8 + 104] = ecc_block(sector[0x0C:0x0C + 2340 + 172], 52, 43, 86, 88)
    sector[12:16] = addr
    return sector


# ---------------- disco ----------------
def parse_cue(path):
    base = os.path.dirname(os.path.abspath(path))
    files = []
    for line in open(path, encoding="latin-1"):
        m = re.match(r'\s*FILE\s+"(.+)"\s+BINARY', line, re.I)
        if m:
            files.append(os.path.join(base, m.group(1)))
    if not files:
        raise SystemExit("Nenhum arquivo BINARY no .cue")
    for f in files:
        if not os.path.isfile(f):
            raise SystemExit("Arquivo do .cue nao encontrado: " + f)
    return files


def find_file(f, iso_path):
    def form1(lba):
        f.seek(lba * RAW + 24)
        return f.read(2048)

    pvd = form1(16)
    if pvd[1:6] != b"CD001":
        raise SystemExit("A primeira faixa nao e uma imagem MODE2/2352 de PS1")
    root = pvd[156:190]
    lba, size = struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0]
    for part in [p for p in iso_path.upper().split("/") if p]:
        data = b"".join(form1(lba + i) for i in range((size + 2047) // 2048))
        pos, found = 0, None
        while pos < len(data):
            ln = data[pos]
            if ln == 0:
                pos = (pos // 2048 + 1) * 2048
                continue
            rec = data[pos:pos + ln]
            name = rec[33:33 + rec[32]].decode("latin-1").split(";")[0].upper()
            if name == part:
                found = (struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0])
                break
            pos += ln
        if not found:
            return None
        lba, size = found
    return lba, size


def read_file(f, lba, size):
    out = bytearray()
    for i in range((size + 2047) // 2048):
        f.seek((lba + i) * RAW + 24)
        out += f.read(2048)
    return bytes(out[:size])


def apply_diff(orig, packed):
    data = zlib.decompress(base64.b64decode(packed))
    out = bytearray(orig)
    pos = 0
    while pos < len(data):
        off, ln = struct.unpack_from("<II", data, pos)
        pos += 8
        out[off:off + ln] = data[pos:pos + ln]
        pos += ln
    return bytes(out)


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def identify(tracks):
    with open(tracks[0], "rb") as f:
        for key, (name, iso, osha, osize, tsha, packed) in GAMES.items():
            loc = find_file(f, iso)
            if not loc:
                continue
            lba, size = loc
            data = read_file(f, lba, size)
            h = sha256(data)
            if h == tsha:
                raise SystemExit("Este CD de %s ja tem o patch PSXTHPS-NET." % name)
            if size != osize or h != osha:
                raise SystemExit("O %s deste CD nao e o esperado para %s (versao/regiao diferente ou modificado).\n"
                                 "O patch e para a versao USA original." % (iso, name))
            for i in range((size + 2047) // 2048):
                f.seek((lba + i) * RAW)
                raw = f.read(RAW)
                if raw[0x12] & 0x20 or bytes(fix_mode2_form1(bytearray(raw))) != raw:
                    raise SystemExit("Setores do executavel com EDC/ECC inesperado. A imagem esta em MODE2/2352 sem alteracoes?")
            return key, lba, size, data
    raise SystemExit("Nenhum Tony Hawk's Pro Skater (USA) reconhecido neste CD. Jogos aceitos:\n  " +
                     "\n  ".join(g[0] for g in GAMES.values()))


def main():
    ap = argparse.ArgumentParser(description="PSXTHPS-NET patcher " + VERSION)
    ap.add_argument("cue", nargs="?", help="o .cue do seu CD original")
    ap.add_argument("--out", help="pasta de saida (padrao: ao lado do .cue)")
    a = ap.parse_args()
    interactive = a.cue is None

    print("PSXTHPS-NET patcher %s" % VERSION)
    cue = a.cue or input("Caminho do .cue do CD original: ").strip().strip('"')
    tracks = parse_cue(cue)
    key, lba, size, orig = identify(tracks)
    name, iso, _, _, target_sha, packed = GAMES[key]
    print("CD reconhecido: %s (%s) OK" % (name, iso))

    new = apply_diff(orig, packed)
    if sha256(new) != target_sha:
        raise SystemExit("Falha interna: o resultado do patch nao confere")

    base = os.path.splitext(os.path.basename(cue))[0]
    out_dir = a.out or os.path.join(os.path.dirname(os.path.abspath(cue)), "%s (PSXTHPS-NET)" % base)
    if os.path.abspath(out_dir) == os.path.dirname(os.path.abspath(cue)):
        raise SystemExit("A pasta de saida precisa ser diferente da pasta do CD original")
    os.makedirs(out_dir, exist_ok=True)
    for t in tracks:
        print("Copiando", os.path.basename(t))
        shutil.copyfile(t, os.path.join(out_dir, os.path.basename(t)))
    shutil.copyfile(cue, os.path.join(out_dir, os.path.basename(cue)))

    data_track = os.path.join(out_dir, os.path.basename(tracks[0]))
    changed = 0
    with open(data_track, "r+b") as f:
        for i in range((size + 2047) // 2048):
            chunk = new[i * 2048:(i + 1) * 2048]
            if chunk == orig[i * 2048:(i + 1) * 2048]:
                continue
            chunk += bytes(2048 - len(chunk))
            f.seek((lba + i) * RAW)
            sec = bytearray(f.read(RAW))
            sec[24:24 + 2048] = chunk
            fix_mode2_form1(sec)
            f.seek((lba + i) * RAW)
            f.write(sec)
            changed += 1
        if sha256(read_file(f, lba, size)) != target_sha:
            raise SystemExit("A verificacao depois de gravar falhou")
    print("\nPronto: %s, %d setores alterados, verificado." % (name, changed))
    print("CD com patch: %s" % os.path.join(out_dir, os.path.basename(cue)))
    if interactive:
        input("\nEnter para sair...")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0):
            print("\nERRO:", e.code)
            if len(sys.argv) < 2:
                input("\nEnter para sair...")
            sys.exit(1)
        raise
