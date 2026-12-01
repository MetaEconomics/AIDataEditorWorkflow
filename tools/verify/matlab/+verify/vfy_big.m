% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function out = vfy_big(op, a, b)
% VFY_BIG  Digit-string arithmetic on non-negative integers: 'cmp' -> -1/0/1, 'add' -> a + b,
% 'sub' -> a - b (a >= b), 'strip' -> a without leading zeros ('0' for zero).
  switch op
    case 'strip'
      out = regexprep(a, '^0+', '');
      if isempty(out)
        out = '0';
      end
    case 'cmp'
      a = verify.vfy_big('strip', a); b = verify.vfy_big('strip', b);
      if numel(a) ~= numel(b)
        out = sign(numel(a) - numel(b));
      elseif strcmp(a, b)
        out = 0;
      else
        out = 1;
        for i = 1:numel(a)
          if a(i) ~= b(i)
            out = sign(a(i) - b(i));
            break;
          end
        end
      end
    case {'add', 'sub'}
      n = max(numel(a), numel(b));
      x = [repmat('0', 1, n - numel(a)) a] - '0';
      y = [repmat('0', 1, n - numel(b)) b] - '0';
      r = zeros(1, n); carry = 0;
      for i = n:-1:1
        if strcmp(op, 'add')
          s = x(i) + y(i) + carry; r(i) = mod(s, 10); carry = floor(s / 10);
        else
          s = x(i) - y(i) - carry;
          if s < 0
            s = s + 10; carry = 1;
          else
            carry = 0;
          end
          r(i) = s;
        end
      end
      out = char(r + '0');
      if strcmp(op, 'add') && carry
        out = ['1' out];
      end
      out = verify.vfy_big('strip', out);
    otherwise
      error('vfy_big: no such operation %s', op);
  end
end
