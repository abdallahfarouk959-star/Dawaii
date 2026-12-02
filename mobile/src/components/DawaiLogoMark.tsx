import React from "react";
import { Text, View } from "react-native";
import Svg, { Circle, Path } from "react-native-svg";
import { FONTS } from "../theme/tokens";

interface Props {
  size?: number;
  dark?: boolean;
  showWordmark?: boolean;
  wordmarkSize?: number;
}

/**
 * Exact Bowl of Hygieia SVG geometry from the Dawai logo reveal.
 * Original bounding box: x=[945..1235], y=[212..660] -> viewBox "945 212 290 448"
 */
export function DawaiLogoMark({
  size = 44,
  dark = false,
  showWordmark = false,
  wordmarkSize = 26,
}: Props) {
  const deep = dark ? "#F6F7F6" : "#2F4D3C";
  const sage = "#8CA893";
  const eye = dark ? "#1A2E23" : "#F6F7F6";
  const width = Math.round((size * 290) / 448);

  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
      <Svg width={width} height={size} viewBox="945 212 290 448">
        <Path d="M1078 402H1106V612H1078Z" fill={deep} />
        <Path
          d="M1058 610C1075 610 1100 608 1120 600C1148 585 1138 564 1110 556C1075 548 1038 540 1030 510C1022 478 1050 452 1100 435C1150 418 1195 395 1208 362C1214 345 1214 335 1210 305C1205 268 1170 234 1120 230C1085 228 1050 240 1026 262"
          fill="none"
          stroke={sage}
          strokeWidth={30}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <Path
          d="M962 298H1220C1214 358 1165 400 1106 402H1078C1018 400 968 358 962 298Z"
          fill={deep}
        />
        <Path
          d="M1015 645C1040 622 1068 614 1092 614C1122 614 1150 624 1167 645Z"
          fill={deep}
        />
        <Circle cx={1050} cy={248} r={5.5} fill={eye} />
        <Path
          d="M1022 274L1006 277M1006 277L1001 272M1006 277L1010 284"
          stroke={deep}
          strokeWidth={2.5}
          strokeLinecap="round"
        />
      </Svg>
      {showWordmark ? (
        <Text
          style={{
            fontFamily: FONTS.arExtraBold,
            fontSize: wordmarkSize,
            color: deep,
            lineHeight: Math.round(wordmarkSize * 1.35),
          }}
        >
          دوائي
        </Text>
      ) : null}
    </View>
  );
}
