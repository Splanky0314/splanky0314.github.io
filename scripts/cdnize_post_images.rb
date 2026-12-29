#!/usr/bin/env ruby
# frozen_string_literal: true

require "digest"
require "fileutils"
require "open3"
require "optparse"
require "pathname"
require "tmpdir"
require "uri"

IMAGE_EXTENSIONS = %w[.png .jpg .jpeg .gif .webp .svg .avif].freeze
DEFAULT_CDN_ROOT = ENV.fetch("DAEUNWORLD_CDN_DIR", "/Users/daeunkim/Dev/DaeunWorld-CDN")
DEFAULT_BASE_URL = "https://daeunworld.xyz/CDN"
# 본문 폭의 2배(레티나)를 넘는 사진은 CDN 트래픽만 늘리므로 긴 변 기준으로 줄인다.
DEFAULT_MAX_EDGE = 1600
RESIZABLE_EXTENSIONS = %w[.png .jpg .jpeg].freeze
LARGE_IMAGE_BYTES = 1024 * 1024

Options = Struct.new(
  :repo_root,
  :cdn_root,
  :base_url,
  :dry_run,
  :paths_from,
  :cdn_paths_out,
  :post_paths_out,
  :max_edge,
  keyword_init: true
)

CopyPlan = Struct.new(:source_abs, :prepared_abs, :target_abs, :target_rel, :note, keyword_init: true)
PreparedImage = Struct.new(:path, :sha, :note, keyword_init: true)

class CdnizePostImages
  attr_reader :changed_posts, :copy_plans

  def initialize(options)
    @repo_root = File.expand_path(options.repo_root)
    @cdn_root = File.expand_path(options.cdn_root)
    @base_url = options.base_url.chomp("/")
    @dry_run = options.dry_run
    @max_edge = options.max_edge
    @errors = []
    @prepared = {}
    @url_cache = {}
    @copy_plans = []
    @copy_plans_by_rel = {}
    @planned_target_shas = {}
    @changed_posts = []
  end

  def run(post_paths)
    Dir.mktmpdir("cdnize-images") do |tmp_dir|
      @tmp_dir = tmp_dir
      process(post_paths)
    end
  end

  private

  def process(post_paths)
    rewrites = post_paths.map { |path| build_rewrite(path) }

    unless @errors.empty?
      warn "Error: local image CDN conversion failed."
      @errors.each { |error| warn "  - #{error}" }
      return false
    end

    apply_copy_plans
    apply_rewrites(rewrites)
    print_summary(rewrites)
    true
  end

  def build_rewrite(post_rel)
    post_abs = File.expand_path(post_rel, @repo_root)

    unless File.file?(post_abs)
      @errors << "#{post_rel}: staged post file does not exist"
      return { path: post_rel, before: "", after: "" }
    end

    content = File.read(post_abs, encoding: "UTF-8")
    rewritten = rewrite_content(content, post_rel, post_abs)
    { path: post_rel, before: content, after: rewritten }
  rescue StandardError => e
    @errors << "#{post_rel}: cannot read post (#{e.message})"
    { path: post_rel, before: "", after: "" }
  end

  def rewrite_content(content, post_rel, post_abs)
    in_fence = false
    in_front_matter = content.lines.first&.strip == "---"

    content.lines.each_with_index.map do |line, index|
      if in_front_matter
        in_front_matter = false if index.positive? && line.strip == "---"
        next rewrite_front_matter_image(line, post_rel, post_abs)
      end

      if line.match?(/\A\s*(```|~~~)/)
        in_fence = !in_fence
        next line
      end

      next line if in_fence

      # 인라인 코드(`...`) 안의 이미지 문법은 예시 글자이므로 건드리지 않는다.
      line.split(/(`[^`\n]*`)/, -1).each_with_index.map do |part, part_index|
        next part if part_index.odd?

        rewrite_html_images(rewrite_markdown_images(part, post_rel, post_abs), post_rel, post_abs)
      end.join
    end.join
  end

  # A leading slash is a file served by the blog repository itself (assets/...).
  def rewrite_front_matter_image(line, post_rel, post_abs)
    match = line.match(/\A(\s*(?:banner|image|path):\s*)(["']?)([^"'\n]+?)\2(\s*)\z/)
    return line if match.nil? || match[3].start_with?("/")

    url = cdn_url_for(match[3], post_rel, post_abs)
    url ? "#{match[1]}#{match[2]}#{url}#{match[2]}#{match[4]}" : line
  end

  def rewrite_markdown_images(line, post_rel, post_abs)
    output = +""
    cursor = 0

    while (start_idx = line.index("![", cursor))
      alt_end = find_unescaped(line, "]", start_idx + 2)
      break unless alt_end

      unless line[alt_end + 1] == "("
        output << line[cursor..alt_end]
        cursor = alt_end + 1
        next
      end

      target_start = alt_end + 2
      target_end = find_markdown_target_end(line, target_start)
      break unless target_end

      output << line[cursor...start_idx]
      raw_target = line[target_start...target_end]
      replacement = markdown_target_replacement(raw_target, post_rel, post_abs)

      output << line[start_idx...target_start]
      output << (replacement || raw_target)
      output << ")"
      cursor = target_end + 1
    end

    output << line[cursor..] if cursor < line.length
    output
  end

  def rewrite_html_images(line, post_rel, post_abs)
    line.gsub(/(<img\b[^>]*?\bsrc\s*=\s*)(["'])([^"']+)(\2)/i) do
      match = Regexp.last_match
      url = cdn_url_for(match[3], post_rel, post_abs)
      url ? "#{match[1]}#{match[2]}#{url}#{match[4]}" : match[0]
    end
  end

  def markdown_target_replacement(raw_target, post_rel, post_abs)
    parsed = parse_markdown_target(raw_target)
    return nil unless parsed

    prefix, local_ref, suffix = parsed
    url = cdn_url_for(local_ref, post_rel, post_abs)
    url ? "#{prefix}#{url}#{suffix}" : nil
  end

  def parse_markdown_target(raw_target)
    if (angle_start = raw_target.index("<"))
      angle_end = raw_target.index(">", angle_start + 1)
      return nil unless angle_end

      return [
        raw_target[0...angle_start + 1],
        raw_target[angle_start + 1...angle_end],
        raw_target[angle_end..]
      ]
    end

    target_start = raw_target.index(/\S/)
    return nil unless target_start

    target_tail = raw_target[target_start..]
    extension_match = target_tail.match(/\.(?:png|jpe?g|gif|webp|svg|avif)(?:[?#][^\s)]*)?/i)
    return nil unless extension_match

    target_end = target_start + extension_match.end(0)
    [
      raw_target[0...target_start],
      raw_target[target_start...target_end],
      raw_target[target_end..] || ""
    ]
  end

  def find_unescaped(text, needle, from_index)
    index = from_index

    while index < text.length
      return index if text[index] == needle && !escaped?(text, index)

      index += 1
    end

    nil
  end

  def find_markdown_target_end(text, from_index)
    depth = 0
    quote = nil
    index = from_index

    while index < text.length
      char = text[index]

      if escaped?(text, index)
        index += 1
        next
      end

      if quote
        quote = nil if char == quote
      elsif char == '"' || char == "'"
        quote = char
      elsif char == "("
        depth += 1
      elsif char == ")"
        return index if depth.zero?

        depth -= 1
      end

      index += 1
    end

    nil
  end

  def escaped?(text, index)
    slash_count = 0
    cursor = index - 1

    while cursor >= 0 && text[cursor] == "\\"
      slash_count += 1
      cursor -= 1
    end

    slash_count.odd?
  end

  def cdn_url_for(local_ref, post_rel, post_abs)
    return nil unless local_image_reference?(local_ref)

    @url_cache[[post_rel, local_ref]] ||= begin
      source_abs, url_suffix = resolve_source(local_ref, post_abs)
      target_rel = plan_target(source_abs, cdn_subdir(post_rel))
      "#{@base_url}/#{encode_path(target_rel)}#{url_suffix}"
    rescue StandardError => e
      @errors << "#{post_rel}: #{e.message}"
      nil
    end
  end

  def local_image_reference?(ref)
    stripped = ref.strip
    return false if stripped.empty?
    return false if stripped.match?(%r{\A(?:https?:)?//}i)
    return false if stripped.match?(/\A(?:data|mailto):/i)
    return false if stripped.start_with?("#")
    return false if stripped.include?("{{") || stripped.include?("{%")

    path_part, = split_url_suffix(stripped)
    IMAGE_EXTENSIONS.include?(File.extname(path_part).downcase)
  end

  def resolve_source(local_ref, post_abs)
    path_part, suffix = split_url_suffix(local_ref.strip)
    decoded_path = URI::DEFAULT_PARSER.unescape(path_part)
    candidates = []

    if Pathname.new(decoded_path).absolute?
      candidates << decoded_path
      candidates << File.expand_path(decoded_path.delete_prefix("/"), @repo_root)
    else
      candidates << File.expand_path(decoded_path, File.dirname(post_abs))
    end

    source_abs = candidates.find { |candidate| File.file?(candidate) }
    raise "missing local image #{local_ref.inspect}" unless source_abs

    [source_abs, suffix]
  end

  def split_url_suffix(ref)
    match = ref.match(/\A([^?#]*)([?#].*)?\z/)
    [match[1], match[2].to_s]
  end

  def cdn_subdir(post_rel)
    parts = post_rel.split("/")
    raise "#{post_rel}: expected _posts/<category>/<post>.md" unless parts.length >= 3 && parts[0] == "_posts"

    category = parts[1]
    post_slug = File.basename(post_rel, ".md")
    File.join(category, post_slug)
  end

  def plan_target(source_abs, subdir)
    prepared = prepare_image(source_abs)
    source_sha = prepared.sha
    basename = File.basename(source_abs)
    target_rel = available_target_rel(subdir, basename, source_sha)
    target_abs = File.join(@cdn_root, target_rel)

    unless File.file?(target_abs) || @planned_target_shas.key?(target_rel)
      @planned_target_shas[target_rel] = source_sha
      @copy_plans_by_rel[target_rel] = CopyPlan.new(
        source_abs: source_abs,
        prepared_abs: prepared.path,
        target_abs: target_abs,
        target_rel: target_rel,
        note: prepared.note
      )
      @copy_plans = @copy_plans_by_rel.values
    end

    target_rel
  end

  # CDN에 올릴 파일을 미리 만든다. 중복 판정도 원본이 아닌 이 결과물의 SHA로 해야
  # 같은 글을 다시 변환할 때 이미 올라간 축소본을 재사용한다.
  def prepare_image(source_abs)
    @prepared[source_abs] ||= begin
      resized = resize_image(source_abs)
      path = resized ? resized[:path] : source_abs
      size = File.size(path)
      notes = []
      notes << "resized #{resized[:from]} -> #{resized[:to]}, #{format_bytes(File.size(source_abs))} -> #{format_bytes(size)}" if resized
      notes << "#{format_bytes(size)}, over 1 MB" if size > LARGE_IMAGE_BYTES
      note = notes.empty? ? nil : notes.join("; ")
      PreparedImage.new(path: path, sha: Digest::SHA256.file(path).hexdigest, note: note)
    end
  end

  def resize_image(source_abs)
    return nil unless @max_edge
    return nil unless RESIZABLE_EXTENSIONS.include?(File.extname(source_abs).downcase)

    width, height = image_dimensions(source_abs)
    return nil unless width && height && [width, height].max > @max_edge

    out = File.join(@tmp_dir, "#{@prepared.size}-#{File.basename(source_abs)}")
    _output, status = Open3.capture2e("sips", "-Z", @max_edge.to_s, source_abs, "--out", out)
    return nil unless status.success? && File.file?(out)
    # 재인코딩으로 오히려 커지면 원본을 그대로 올린다.
    return nil if File.size(out) >= File.size(source_abs)

    new_width, new_height = image_dimensions(out)
    { path: out, from: "#{width}x#{height}", to: "#{new_width}x#{new_height}" }
  rescue Errno::ENOENT
    nil
  end

  def image_dimensions(path)
    output, status = Open3.capture2e("sips", "-g", "pixelWidth", "-g", "pixelHeight", path)
    return [nil, nil] unless status.success?

    width = output[/pixelWidth:\s*(\d+)/, 1]&.to_i
    height = output[/pixelHeight:\s*(\d+)/, 1]&.to_i
    [width, height]
  end

  def format_bytes(bytes)
    format("%.1f MB", bytes / 1024.0 / 1024.0)
  end

  def available_target_rel(subdir, basename, source_sha)
    ext = File.extname(basename)
    stem = File.basename(basename, ext)
    candidates = [basename]
    [8, 12, 16, 64].each { |length| candidates << "#{stem}-#{source_sha[0, length]}#{ext}" }

    candidates.each do |candidate|
      target_rel = File.join(subdir, candidate)
      return target_rel if target_available?(target_rel, source_sha)
    end

    sequence = 2
    loop do
      target_rel = File.join(subdir, "#{stem}-#{source_sha[0, 16]}-#{sequence}#{ext}")
      return target_rel if target_available?(target_rel, source_sha)

      sequence += 1
    end
  end

  def target_available?(target_rel, source_sha)
    target_abs = File.join(@cdn_root, target_rel)

    if File.file?(target_abs)
      return Digest::SHA256.file(target_abs).hexdigest == source_sha
    end

    planned_sha = @planned_target_shas[target_rel]
    return planned_sha == source_sha if planned_sha

    !File.exist?(target_abs)
  end

  def apply_copy_plans
    @copy_plans.each do |plan|
      next if @dry_run

      FileUtils.mkdir_p(File.dirname(plan.target_abs))
      FileUtils.cp(plan.prepared_abs, plan.target_abs)
    end
  end

  def apply_rewrites(rewrites)
    rewrites.each do |rewrite|
      next if rewrite[:before] == rewrite[:after]

      @changed_posts << rewrite[:path]
      next if @dry_run

      File.write(File.expand_path(rewrite[:path], @repo_root), rewrite[:after], encoding: "UTF-8")
    end
  end

  def print_summary(rewrites)
    changed_count = rewrites.count { |rewrite| rewrite[:before] != rewrite[:after] }

    if changed_count.zero? && @copy_plans.empty?
      puts "No local post images needed CDN conversion."
      return
    end

    action = @dry_run ? "Would convert" : "Converted"
    puts "#{action} local post images:"
    @copy_plans.each do |plan|
      line = "  CDN #{plan.target_rel} <= #{plan.source_abs}"
      line += " (#{plan.note})" if plan.note
      puts line
    end
    @changed_posts.each do |post_path|
      puts "  Post #{post_path}"
    end
  end

  def encode_path(path)
    path.split(File::SEPARATOR).map { |segment| encode_segment(segment) }.join("/")
  end

  def encode_segment(segment)
    segment.to_s.encode("UTF-8").bytes.map do |byte|
      char = byte.chr
      if char.match?(/[A-Za-z0-9._~-]/)
        char
      else
        format("%%%02X", byte)
      end
    end.join
  end
end

def parse_options(argv)
  options = Options.new(
    repo_root: File.expand_path("..", __dir__),
    cdn_root: DEFAULT_CDN_ROOT,
    base_url: DEFAULT_BASE_URL,
    dry_run: false,
    max_edge: DEFAULT_MAX_EDGE
  )

  OptionParser.new do |parser|
    parser.banner = "Usage: scripts/cdnize_post_images.rb [options] [post.md ...]"
    parser.on("--repo-root PATH", "DaeunWorld repository root") { |path| options.repo_root = path }
    parser.on("--cdn-root PATH", "CDN repository root") { |path| options.cdn_root = path }
    parser.on("--base-url URL", "CDN base URL") { |url| options.base_url = url }
    parser.on("--paths-from PATH", "NUL-separated post path input") { |path| options.paths_from = path }
    parser.on("--cdn-paths-out PATH", "Write copied CDN paths as NUL-separated output") { |path| options.cdn_paths_out = path }
    parser.on("--post-paths-out PATH", "Write changed post paths as NUL-separated output") { |path| options.post_paths_out = path }
    parser.on("--max-edge PX", Integer, "Shrink PNG/JPEG whose longest side exceeds PX (default #{DEFAULT_MAX_EDGE})") { |px| options.max_edge = px }
    parser.on("--no-resize", "Copy images at original size") { options.max_edge = nil }
    parser.on("--dry-run", "Print planned changes without writing files") { options.dry_run = true }
  end.parse!(argv)

  [options, argv]
end

def post_markdown_path?(path)
  path.start_with?("_posts/") && File.extname(path).casecmp(".md").zero?
end

def normalize_post_path(path, repo_root)
  expanded = File.expand_path(path, repo_root)
  Pathname.new(expanded).relative_path_from(Pathname.new(repo_root)).to_s
rescue ArgumentError
  path
end

def read_nul_paths(path)
  File.binread(path).split("\0").reject(&:empty?)
end

def staged_post_paths(repo_root)
  output, status = Open3.capture2e(
    "git", "-C", repo_root, "diff", "--cached", "--name-only", "-z", "--diff-filter=AM", "--", "_posts"
  )

  abort output unless status.success?

  output.split("\0").reject(&:empty?)
end

def selected_post_paths(options, args)
  repo_root = File.expand_path(options.repo_root)
  paths =
    if options.paths_from
      read_nul_paths(options.paths_from)
    elsif args.empty?
      staged_post_paths(repo_root)
    else
      args
    end

  paths
    .map { |path| normalize_post_path(path, repo_root) }
    .select { |path| post_markdown_path?(path) }
    .uniq
end

def write_nul_paths(path, paths)
  return unless path

  payload = paths.empty? ? "" : "#{paths.join("\0")}\0"
  File.binwrite(path, payload)
end

options, args = parse_options(ARGV)
post_paths = selected_post_paths(options, args)

if post_paths.empty?
  puts "No staged Markdown posts found."
  write_nul_paths(options.cdn_paths_out, [])
  write_nul_paths(options.post_paths_out, [])
  exit 0
end

processor = CdnizePostImages.new(options)
success = processor.run(post_paths)

write_nul_paths(options.cdn_paths_out, processor.copy_plans.map(&:target_rel)) if success
write_nul_paths(options.post_paths_out, processor.changed_posts) if success

exit(success ? 0 : 1)
