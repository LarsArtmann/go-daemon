package daemon

import (
	"bytes"
	"encoding/json/v2"

	"github.com/larsartmann/go-codec"
)

// JSONv2Codec implements codec.Codec over encoding/json/v2 with caller-chosen
// options, so a consumer can pin json/v2 semantics (omitzero tags,
// deterministic map ordering, duration formats) or the v1 wire shapes
// (FormatNilSliceAsNull, FormatDurationAsNano) explicitly, independent of
// which backend go-codec's default JSONCodec was built with. That default
// follows the toolchain's jsonv2 experiment; see the dependency notes in
// AGENTS.md.
//
// The zero value marshals and unmarshals with pure json/v2 defaults, which
// differ from encoding/json (v1) in observable ways:
//
//   - time.Duration has no default representation: Encode and Decode return a
//     semantic error unless encoding/json.FormatDurationAsNano(true) is set.
//   - map iteration order is non-deterministic unless
//     json.Deterministic(true) is set.
//   - nil maps and slices marshal as {} and [] instead of null unless
//     json.FormatNilMapAsNull(true) / json.FormatNilSliceAsNull(true) are set.
//   - Decode matches struct field names case-sensitively unless
//     json.MatchCaseInsensitiveNames(true) is set.
//
// Wire it into negotiation with WithJSONCodec(JSONv2Codec{...}). It reports
// codec.EncodingJSON, so ContentTypeFor and WriteEncoded treat it exactly
// like the default JSON codec, including the zero-allocation buffer path.
//
// JSONv2Codec cannot satisfy go-codec's codec.DeterministicCodec, the marker
// interface for codecs whose Encode output is byte-deterministic and safe for
// cryptographic signing. The interface is closed: it embeds Codec plus the
// unexported signingSafe() method, so only codecs defined inside go-codec can
// implement it. As of go-codec v0.3.3 no exported go-codec function takes a
// DeterministicCodec; the interface exists so that signing code can accept it
// at compile time (go-codec's doc.go). A consumer that needs the interface
// must use one of go-codec's own codec types: CBORCodec or CBORCompactCodec
// always, JSONCodec in the v2 build. JSONv2Codec with json.Deterministic(true)
// still produces deterministic output; it only cannot say so at the type
// level.
type JSONv2Codec struct {
	// MarshalOptions configure Encode and EncodeToBuffer, e.g.
	// json.Deterministic(true) or encoding/json.FormatDurationAsNano(true).
	// Nil means json/v2 defaults.
	MarshalOptions []json.Options

	// UnmarshalOptions configure Decode, e.g.
	// json.MatchCaseInsensitiveNames(true). Nil means json/v2 defaults.
	UnmarshalOptions []json.Options
}

var (
	_ codec.Codec         = JSONv2Codec{}
	_ codec.BufferEncoder = JSONv2Codec{}
)

// Encoding identifies JSON as the serialization format.
func (JSONv2Codec) Encoding() codec.Encoding { return codec.EncodingJSON }

// Encode marshals v to JSON bytes with the configured marshal options.
func (c JSONv2Codec) Encode(v any) ([]byte, error) {
	//nolint:wrapcheck // thin adapter: pass json/v2 errors through verbatim
	return json.Marshal(v, c.MarshalOptions...)
}

// Decode unmarshals JSON bytes into v with the configured unmarshal options.
func (c JSONv2Codec) Decode(data []byte, v any) error {
	//nolint:wrapcheck // thin adapter: pass json/v2 errors through verbatim
	return json.Unmarshal(data, v, c.UnmarshalOptions...)
}

// EncodeToBuffer writes the JSON encoding of v directly into buf, avoiding
// the allocation Encode returns. Implements codec.BufferEncoder, so
// WriteEncoded takes the zero-allocation path.
func (c JSONv2Codec) EncodeToBuffer(v any, buf *bytes.Buffer) error {
	//nolint:wrapcheck // thin adapter: pass json/v2 errors through verbatim
	return json.MarshalWrite(buf, v, c.MarshalOptions...)
}
