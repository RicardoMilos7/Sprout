#import <AVFAudio/AVFAudio.h>
#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#import <UIKit/UIKit.h>
#include "../sprout_mobile.h"

/* Standalone unsigned simulator host; no signing credentials or app service.
   Acknowledge render failure visibly even while the independent PCM cue works. */
@interface ProbeView : UIView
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
        // BLOCKED(carrot#2118): OS output only; the actual cue is Carrot PCM.
        size_t count = sprout_mobile_click(NULL, 0);
        if (count > 0 && count <= 16384) {
            NSMutableData *wave = [NSMutableData dataWithLength:count];
            if (sprout_mobile_click(wave.mutableBytes, count) == count) {
                _sound = [[AVAudioPlayer alloc] initWithData:wave error:nil];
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
    if (_game) { sprout_mobile_close(_game); _game = 0; }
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
    int32_t status = sprout_mobile_open(2, (uintptr_t)(__bridge void *)_metal,
                                        (uint32_t)size.width, (uint32_t)size.height, &_game);
    if (status == 1) status = sprout_mobile_draw(_game, 0);
    _label.text = status == 1 ? @"" : [NSString stringWithFormat:
        @"Native GPU not presented (%d)\nCarrot #2116 · tap to test PCM", status];
}
- (void)setPressed:(BOOL)value {
    if (_pressed == value) return;
    _pressed = value;
    if (_game && sprout_mobile_draw(_game, value) < 0) _label.text = @"GPU draw failed";
    if (value) {
        _sound.currentTime = 0;
        if (![_sound play]) _label.text = @"PCM playback failed";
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
