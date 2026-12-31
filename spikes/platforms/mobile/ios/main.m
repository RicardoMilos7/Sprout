#import <AVFAudio/AVFAudio.h>
#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#import <UIKit/UIKit.h>
#include <stdio.h>
#include "../sprout_mobile.h"

/* Every line is something that happened: drive.py reads them. */
static void report(NSString *line) { printf("PROBE %s\n", line.UTF8String); fflush(stdout); }

/* Standalone unsigned simulator host; no signing credentials or app service.
   Acknowledge render failure visibly even while the independent PCM cue works. */
@interface ProbeView : UIView <AVAudioPlayerDelegate>
@end
@implementation ProbeView {
    uintptr_t _game;
    CAMetalLayer *_metal;
    UILabel *_label;
    AVAudioPlayer *_sound;
    CGSize _lastSize;
    BOOL _pressed;
}
+ (Class)layerClass { return [CAMetalLayer class]; }
- (instancetype)initWithFrame:(CGRect)frame {
    if ((self = [super initWithFrame:frame])) {
        _metal = (CAMetalLayer *)self.layer;
        _metal.device = MTLCreateSystemDefaultDevice();
        _metal.pixelFormat = MTLPixelFormatBGRA8Unorm;
        self.backgroundColor = UIColor.darkGrayColor;
        _label = [UILabel new];
        _label.textColor = UIColor.whiteColor;
        _label.textAlignment = NSTextAlignmentCenter;
        _label.numberOfLines = 0;
        _label.font = [UIFont preferredFontForTextStyle:UIFontTextStyleBody];
        [self addSubview:_label];
        self.isAccessibilityElement = YES;
        self.accessibilityLabel = @"Sprout platform triangle";
        // OS output only; the actual cue is Carrot PCM.
        size_t count = sprout_mobile_click(NULL, 0);
        if (count > 0 && count <= 16384) {
            NSMutableData *wave = [NSMutableData dataWithLength:count];
            if (sprout_mobile_click(wave.mutableBytes, count) == count) {
                _sound = [[AVAudioPlayer alloc] initWithData:wave error:nil];
                _sound.delegate = self;
                _sound.meteringEnabled = YES;
                [_sound prepareToPlay];
            }
        }
        [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(tearDown)
            name:UIApplicationWillResignActiveNotification object:nil];
        [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(resetLayout)
            name:UIApplicationDidBecomeActiveNotification object:nil];
    }
    return self;
}
- (void)resetLayout { _lastSize = CGSizeZero; [self setNeedsLayout]; }
- (void)tearDown {
    if (_game) { sprout_mobile_close(_game); _game = 0; report(@"surface closed"); }
    _pressed = NO;
    [_sound stop];
}
- (void)dealloc {
    [NSNotificationCenter.defaultCenter removeObserver:self];
    [self tearDown];
}
- (void)didMoveToWindow {
    [super didMoveToWindow];
    if (!self.window) [self tearDown];
    else [self resetLayout];
}
- (void)layoutSubviews {
    [super layoutSubviews];
    _label.frame = UIEdgeInsetsInsetRect(self.bounds, self.safeAreaInsets);
    if (!self.window || UIApplication.sharedApplication.applicationState == UIApplicationStateBackground) return;
    CGFloat scale = self.window.screen.scale;
    CGSize size = CGSizeMake(round(self.bounds.size.width * scale), round(self.bounds.size.height * scale));
    if (CGSizeEqualToSize(_lastSize, size)) return;
    [self tearDown];
    _lastSize = size;
    if (size.width < 1 || size.height < 1) return;
    _metal.drawableSize = size;
    if (!_metal.device) {
        report(@"Metal unavailable: MTLCreateSystemDefaultDevice returned nil");
    }
    int32_t status = sprout_mobile_open(2, (uintptr_t)(__bridge void *)_metal,
                                        (uint32_t)size.width, (uint32_t)size.height, &_game);
    report([NSString stringWithFormat:@"open %dx%d status=%d", (int)size.width, (int)size.height, status]);
    _label.text = status == 1 ? @"" : [NSString stringWithFormat:
        @"Native GPU not presented (%d)\nTap to test PCM", status];
    if (status == 1) [self paint];
}
- (void)paint {
    int32_t status = sprout_mobile_draw(_game, _pressed);
    report([NSString stringWithFormat:@"draw pressed=%d status=%d", _pressed, status]);
    if (status < 0) _label.text = @"GPU draw failed";
}
- (void)audioPlayerDidFinishPlaying:(AVAudioPlayer *)player successfully:(BOOL)whole {
    report([NSString stringWithFormat:whole ? @"cue played frames=%d" : @"FAIL cue of %d frames was cut",
            (int)lround(player.duration * player.format.sampleRate)]);
}
- (void)audioPlayerDecodeErrorDidOccur:(AVAudioPlayer *)player error:(NSError *)error {
    report([@"FAIL cue: " stringByAppendingString:error.localizedDescription ?: @"unknown"]);
}
- (void)setPressed:(BOOL)value {
    if (_pressed == value) return;
    _pressed = value;
    report(value ? @"touch down" : @"touch up");
    if (_game) [self paint];
    if (value) {
        _sound.currentTime = 0;
        if (![_sound play]) { _label.text = @"PCM playback failed"; report(@"FAIL cue did not start"); return; }
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 20 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
            [self->_sound updateMeters];
            report([NSString stringWithFormat:@"cue peak %.1f dB", [self->_sound peakPowerForChannel:0]]);
        });
    }
}
- (void)touchesBegan:(NSSet<UITouch *> *)t withEvent:(UIEvent *)e { [self setPressed:YES]; }
- (void)touchesEnded:(NSSet<UITouch *> *)t withEvent:(UIEvent *)e { [self setPressed:NO]; }
- (void)touchesCancelled:(NSSet<UITouch *> *)t withEvent:(UIEvent *)e { [self setPressed:NO]; }
@end

@interface App : UIResponder<UIApplicationDelegate>
@property(strong, nonatomic) UIWindow *window;
@end
@implementation App
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *root = [UIViewController new];
    root.view = [[ProbeView alloc] initWithFrame:self.window.bounds];
    self.window.rootViewController = root;
    [self.window makeKeyAndVisible];
    return YES;
}
@end

int main(int argc, char **argv) {
    @autoreleasepool { return UIApplicationMain(argc, argv, nil, NSStringFromClass(App.class)); }
}
