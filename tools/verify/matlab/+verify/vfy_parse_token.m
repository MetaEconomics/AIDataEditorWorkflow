% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function p = vfy_parse_token(token, cls)
% VFY_PARSE_TOKEN  The reading of a printed token under this module's class -> a struct (val, dec,
% text, cls), or [] where this reader reads none (a bound, a middle-dot print, a unit word, the
% percent-as-fraction and unit-word-stripped classes, the flag:, reason: and recorded-status classes, and token-reading, whose value of
% record is the recorded printed_parsed and not the print: the python step reads those). The classes:
% plain (the validator's plain reader: a sign, a currency mark, grouping commas, a decimal or
% leading-dot fraction, plain scientific notation, a percent sign, significance marks, a bracket
% wrapper), sign-glyph (the leading non-digit glyph run read as the minus sign), leading-zero (a
% dropped leading zero restored, dash glyphs read as the minus), prose-approx (a leading hedge --
% about, roughly, around, approximately, nearly -- dropped); a hedged token under plain reads as
% prose-approx; en-dash / en-dash-minus / jpe-sign-glyph are the validator's own names. The value is the
% double nearest the token's digits (verify.vfy_nearest, decided on digit vectors: the reading Python's float()
% gives), never the engine's str2double.
  p = [];
  if nargin < 2 || isempty(cls)
    cls = 'plain';
  end
  if isempty(token)
    t = '';
  else
    t = char(token);
  end
  % the minus glyphs of the validator's list (U+2013, U+2014, U+2012, U+2212, U+02D7, U+FE63, U+FF0D) and the
  % significance marks (U+2217, U+204E, U+066D, U+2020, U+2021, U+00A7), as this engine holds them (vfy_glyph)
  minus = verify.vfy_glyph(8722);
  dashes = cell(1, 7); dash_cps = [8211 8212 8210 8722 727 65123 65293];
  for i = 1:numel(dash_cps)
    dashes{i} = verify.vfy_glyph(dash_cps(i));
  end
  marks = cell(1, 6); mark_cps = [8727 8270 1645 8224 8225 167];
  for i = 1:numel(mark_cps)
    marks{i} = verify.vfy_glyph(mark_cps(i));
  end
  if strcmp(cls, 'leading-zero')
    for i = 1:numel(dashes)
      t = strrep(t, dashes{i}, '-');
    end
    t = regexprep(t, '(?<![0-9.])\.(?=[0-9])', '0.');
  end
  switch cls
    case 'sign-glyph'
      c = 'jpe-sign-glyph';
    case {'leading-zero', ''}
      c = 'plain';
    otherwise
      c = cls;
  end
  s = verify.vfy_trim(t);
  hedged = ~isempty(regexp(s, '^(?i)(about|roughly|around|approximately|nearly)\s*', 'once'));
  if strcmp(c, 'plain') && hedged
    c = 'prose-approx';
  end
  if strcmp(c, 'prose-approx')
    s = verify.vfy_trim(regexprep(s, '^(?i)(about|roughly|around|approximately|nearly)\s*', '', 'once'));
  end
  if any(strcmp(c, {'en-dash', 'en-dash-minus'}))
    for i = 1:numel(dashes)
      if strncmp(s, dashes{i}, numel(dashes{i}))
        s = ['-' verify.vfy_trim(s(numel(dashes{i}) + 1:end))];
        break;
      end
    end
  elseif strcmp(c, 'jpe-sign-glyph')
    s = regexprep(s, '^[^0-9.(\[]+(?=[0-9.])', '-', 'once');
  elseif ~any(strcmp(c, {'plain', 'prose-approx', 'printconv:truncation', 'two-step-rounding'}))
    return;                                  % percent-as-fraction, unit-word-stripped, the flag:, reason: and recorded-status classes, token-reading: the python step reads them
  end
  u = s;
  for i = 1:numel(marks)
    u = strrep(u, marks{i}, '*');
  end
  u = strrep(u, minus, '-');
  pat = '^[({\[]?\s*-?\s*\$?(?:[0-9][0-9,]*(?:\.[0-9]+|\.(?=[eE]))?|\.[0-9]+)(?:[eE][-+]?[0-9]{1,2})?\s*%?\s*\**[)}\]]?\**$';
  if isempty(regexp(u, pat, 'once'))
    return;
  end
  u = regexprep(u, '[(){}\[\]$%,\s*]', '');
  val = verify.vfy_nearest(u);               % the nearest double on digit vectors, never str2double
  parts = regexp(u, '[eE]', 'split');
  mant = parts{1};
  dec = 0;
  if any(mant == '.')
    dec = numel(mant) - find(mant == '.', 1);
  end
  if numel(parts) > 1
    dec = dec - verify.vfy_nearest(parts{2});
  end
  p = struct('val', val, 'dec', dec, 'text', s, 'cls', c);
end
